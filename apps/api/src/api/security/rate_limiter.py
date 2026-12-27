"""Enhanced rate limiting with Redis support and per-endpoint configuration.

Implements:
- In-memory rate limiting (development)
- Redis-based rate limiting (production)
- Per-endpoint rate limits
- Token bucket algorithm
- Sliding window rate limiting
"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from collections import defaultdict

from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from api.security.config import RateLimitSettings


def _header_map(scope: Scope) -> dict[str, str]:
    headers: dict[str, str] = {}
    for key, value in scope.get("headers") or []:
        headers[key.decode("latin-1")] = value.decode("latin-1")
    return headers

logger = logging.getLogger(__name__)


class RateLimitBackend(ABC):
    """Abstract base class for rate limit storage backends."""

    @abstractmethod
    async def is_rate_limited(
        self, key: str, limit: int, window_seconds: int
    ) -> tuple[bool, dict[str, int]]:
        """Check if rate limit is exceeded.

        Args:
            key: Unique identifier for the rate limit (e.g., IP + endpoint)
            limit: Maximum number of requests allowed
            window_seconds: Time window in seconds

        Returns:
            Tuple of (is_limited, metadata) where metadata contains:
            - remaining: Number of requests remaining
            - reset: Unix timestamp when limit resets
        """


class InMemoryRateLimitBackend(RateLimitBackend):
    """In-memory rate limit backend using token bucket algorithm.

    Warning: Not suitable for production with multiple workers.
    Use Redis backend for distributed rate limiting.
    """

    def __init__(self):
        self._buckets: dict[str, list[float]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def is_rate_limited(
        self, key: str, limit: int, window_seconds: int
    ) -> tuple[bool, dict[str, int]]:
        """Check if rate limit exceeded using sliding window."""
        async with self._lock:
            current_time = time.time()
            window_start = current_time - window_seconds

            # Get or create bucket for this key
            bucket = self._buckets[key]

            # Remove expired timestamps
            bucket[:] = [ts for ts in bucket if ts > window_start]

            # Check if limit exceeded
            is_limited = len(bucket) >= limit

            if not is_limited:
                # Add current request to bucket
                bucket.append(current_time)

            # Calculate metadata
            remaining = max(0, limit - len(bucket))
            reset_time = int(current_time + window_seconds)

            metadata = {
                "remaining": remaining,
                "reset": reset_time,
                "limit": limit,
            }

            return is_limited, metadata


class RedisRateLimitBackend(RateLimitBackend):
    """Redis-based rate limit backend for distributed systems.

    Uses Redis sorted sets for efficient sliding window rate limiting.
    """

    def __init__(self, redis_url: str):
        self.redis_url = redis_url
        self._redis = None

    async def _get_redis(self):
        """Get or create Redis connection."""
        if self._redis is None:
            try:
                import redis.asyncio as redis

                self._redis = await redis.from_url(
                    self.redis_url, encoding="utf-8", decode_responses=True
                )
            except ImportError:
                logger.error("redis package not installed. Install with: pip install redis")
                raise

        return self._redis

    async def is_rate_limited(
        self, key: str, limit: int, window_seconds: int
    ) -> tuple[bool, dict[str, int]]:
        """Check if rate limit exceeded using Redis sorted set."""
        try:
            redis = await self._get_redis()
            current_time = time.time()
            window_start = current_time - window_seconds

            # Use Redis sorted set for sliding window
            pipe = redis.pipeline()

            # Remove old entries
            pipe.zremrangebyscore(key, 0, window_start)

            # Count current entries
            pipe.zcard(key)

            # Add current request (with unique score to prevent duplicates)
            request_id = f"{current_time}:{id(key)}"
            pipe.zadd(key, {request_id: current_time})

            # Set expiry on the key
            pipe.expire(key, window_seconds)

            # Execute pipeline
            results = await pipe.execute()
            current_count = results[1]  # Result of ZCARD

            is_limited = current_count >= limit

            # If limited, remove the request we just added
            if is_limited:
                await redis.zrem(key, request_id)

            remaining = max(0, limit - current_count)
            reset_time = int(current_time + window_seconds)

            metadata = {
                "remaining": remaining,
                "reset": reset_time,
                "limit": limit,
            }

            return is_limited, metadata

        except Exception as e:
            logger.error(f"Redis rate limit error: {e}", exc_info=True)
            # Fall back to allowing request if Redis fails
            return False, {"remaining": limit, "reset": int(time.time() + window_seconds), "limit": limit}

    async def close(self):
        """Close Redis connection."""
        if self._redis:
            await self._redis.close()


class EnhancedRateLimitMiddleware:
    """Enhanced rate limiting middleware with configurable per-endpoint limits."""

    def __init__(self, app: ASGIApp, settings: RateLimitSettings):
        self.app = app
        self.settings = settings

        # Initialize backend
        if settings.storage_backend == "redis" and settings.redis_url:
            self.backend: RateLimitBackend = RedisRateLimitBackend(settings.redis_url)
        else:
            if settings.storage_backend == "redis":
                logger.warning(
                    "Redis rate limiting requested but redis_url not provided. "
                    "Falling back to in-memory backend."
                )
            self.backend = InMemoryRateLimitBackend()

        # Define rate limits per endpoint
        self.endpoint_limits = {
            "/api/v1/auth/oauth/token": (60, 3600),
            "/api/v1/auth/oauth/ephemeral": (120, 3600),
            "/api/v1/auth/oauth/ephemeral/revoke": (120, 3600),
            "/api/v1/auth/oauth/ephemeral/me": (120, 3600),
            # Gateway traffic is already bounded by per-team RPM and budgets.
            "/v1/chat/completions": (10_000, 60),
            # Default for other endpoints
            "default": (settings.default_requests_per_minute, 60),
        }

    def _get_client_identifier(self, scope: Scope) -> str:
        """Get unique identifier for the client.

        Uses IP address and can be extended to use API keys, user IDs, etc.
        """
        forwarded_for = _header_map(scope).get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        client = scope.get("client")
        return client[0] if client else "unknown"

    @staticmethod
    def _normalize_path_for_rate_limit(path: str) -> str:
        """Return path as-is (legacy platform_user assessment path normalization removed)."""
        return path

    def _get_rate_limit_for_path(self, path: str) -> tuple[int, int]:
        """Get rate limit configuration for a given path.

        Returns:
            Tuple of (limit, window_seconds)
        """
        normalized = self._normalize_path_for_rate_limit(path)
        # Check for exact match
        if normalized in self.endpoint_limits:
            return self.endpoint_limits[normalized]

        # Check for prefix match
        for endpoint_prefix, (limit, window) in self.endpoint_limits.items():
            if normalized.startswith(endpoint_prefix):
                return limit, window

        # Return default
        return self.endpoint_limits["default"]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Apply rate limiting to requests."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if not self.settings.enabled:
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path in ["/health", "/ready", "/ping", "/metrics", "/"]:
            await self.app(scope, receive, send)
            return

        client_id = self._get_client_identifier(scope)
        limit, window_seconds = self._get_rate_limit_for_path(path)

        if path.startswith("/api/v1/auth/invitation/"):
            path_key = "/api/v1/auth/invitation/:token"
        else:
            path_key = self._normalize_path_for_rate_limit(path)

        rate_limit_key = f"rate_limit:{client_id}:{path_key}"
        is_limited, metadata = await self.backend.is_rate_limited(
            rate_limit_key, limit, window_seconds
        )

        if is_limited:
            logger.warning(
                f"Rate limit exceeded for {client_id} on {path}",
                extra={
                    "client_id": client_id,
                    "path": path,
                    "limit": limit,
                    "window": window_seconds,
                },
            )
            response = JSONResponse(
                status_code=429,
                content={
                    "error": "Rate limit exceeded",
                    "code": "rate_limit_exceeded",
                    "retry_after": metadata["reset"] - int(time.time()),
                },
                headers={
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(metadata["reset"]),
                    "Retry-After": str(metadata["reset"] - int(time.time())),
                },
            )
            await response(scope, receive, send)
            return

        async def send_with_rate_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-RateLimit-Limit"] = str(limit)
                headers["X-RateLimit-Remaining"] = str(metadata["remaining"])
                headers["X-RateLimit-Reset"] = str(metadata["reset"])
            await send(message)

        await self.app(scope, receive, send_with_rate_headers)
