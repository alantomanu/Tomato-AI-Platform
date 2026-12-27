"""Rate limiting middleware for authentication endpoints."""

import time
from collections import defaultdict
from collections.abc import Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from api.api.errors.codes import ErrorCode
from api.api.errors.messages import get_error_message


class InMemoryRateLimiter:
    """
    In-memory rate limiter for development.

    For production, replace with Redis-based rate limiter.
    """

    def __init__(self, requests_per_minute: int = 5) -> None:
        """
        Initialize rate limiter.

        Args:
            requests_per_minute: Maximum requests per minute per IP
        """
        self._requests_per_minute = requests_per_minute
        self._requests: dict[str, list[float]] = defaultdict(list)

    def is_allowed(self, identifier: str) -> bool:
        """
        Check if request is allowed.

        Args:
            identifier: Client identifier (IP address)

        Returns:
            True if request is allowed
        """
        now = time.time()
        cutoff = now - 60  # 60 seconds ago

        # Clean up old requests
        self._requests[identifier] = [
            ts for ts in self._requests[identifier] if ts > cutoff
        ]

        # Check rate limit
        if len(self._requests[identifier]) >= self._requests_per_minute:
            return False

        # Record this request
        self._requests[identifier].append(now)
        return True


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Rate limiting middleware for authentication endpoints.

    Applies rate limiting to sensitive endpoints to prevent abuse.
    """

    def __init__(
        self,
        app: Callable,
        requests_per_minute: int = 5,
    ) -> None:
        """
        Initialize rate limit middleware.

        Args:
            app: FastAPI application
            requests_per_minute: Maximum requests per minute per IP
        """
        super().__init__(app)
        self._rate_limiter = InMemoryRateLimiter(requests_per_minute)
        self._protected_paths = [
            "/api/v1/auth/oauth/token",
            "/api/v1/auth/oauth/ephemeral",
        ]

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process request with rate limiting.

        Args:
            request: FastAPI request
            call_next: Next middleware in chain

        Returns:
            Response
        """
        # Check if path is protected
        if not any(request.url.path.startswith(path) for path in self._protected_paths):
            return await call_next(request)

        # Get client identifier (IP address)
        client_ip = request.client.host if request.client else "unknown"

        # Check rate limit
        if not self._rate_limiter.is_allowed(client_ip):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error_code": ErrorCode.RATE_LIMIT_EXCEEDED.value,
                    "message": get_error_message(ErrorCode.RATE_LIMIT_EXCEEDED),
                },
            )

        # Process request
        return await call_next(request)
