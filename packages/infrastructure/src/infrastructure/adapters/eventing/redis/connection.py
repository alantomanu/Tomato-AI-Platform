"""
Redis connection management for eventing.

Provides centralized Redis connection handling with:
- Connection pooling
- Automatic reconnection
- Health checking
- Configuration via environment
- Resource cleanup
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)


class RedisConnectionManager:
    """
    Centralized Redis connection manager for messaging infrastructure.

    Responsibilities:
    - Manage Redis client lifecycle
    - Handle connection pooling
    - Implement reconnection logic
    - Provide health checks
    - Ensure proper cleanup

    Architecture Rules:
    - Must not contain business logic
    - Should be reusable across publisher and consumer
    - Configuration must be externalized
    - Connection must be lazy-initialized
    """

    def __init__(
        self,
        redis_url: str,
        max_connections: int = 50,
        socket_timeout: float = 5.0,
        socket_connect_timeout: float = 5.0,
        retry_on_timeout: bool = True,
        encoding: str = "utf-8",
        decode_responses: bool = True,
    ) -> None:
        """
        Initialize Redis connection manager.

        Args:
            redis_url: Redis connection URL (e.g., redis://localhost:6379/0)
            max_connections: Maximum connections in pool
            socket_timeout: Socket timeout in seconds
            socket_connect_timeout: Socket connect timeout in seconds
            retry_on_timeout: Whether to retry on timeout
            encoding: Character encoding for responses
            decode_responses: Whether to decode responses to strings
        """
        self.redis_url = redis_url
        self.max_connections = max_connections
        self.socket_timeout = socket_timeout
        self.socket_connect_timeout = socket_connect_timeout
        self.retry_on_timeout = retry_on_timeout
        self.encoding = encoding
        self.decode_responses = decode_responses

        self._client: Any = None
        self._connected = False

    async def connect(self) -> None:
        """
        Initialize Redis connection.

        Creates Redis client with connection pool and configured settings.

        Raises:
            ImportError: If redis package not installed
            Exception: If connection fails
        """
        if self._connected and self._client is not None:
            logger.debug("Redis connection already established")
            return

        try:
            import redis.asyncio as redis
        except ImportError:
            logger.error(
                "redis package not installed. Install with: pip install redis or uv add redis"
            )
            raise

        try:
            self._client = redis.from_url(
                self.redis_url,
                max_connections=self.max_connections,
                socket_timeout=self.socket_timeout,
                socket_connect_timeout=self.socket_connect_timeout,
                retry_on_timeout=self.retry_on_timeout,
                encoding=self.encoding,
                decode_responses=self.decode_responses,
            )

            # Test connection
            await self._client.ping()

            self._connected = True
            logger.info(
                "Redis connection established",
                extra={
                    "redis_url": self._mask_credentials(self.redis_url),
                    "max_connections": self.max_connections,
                },
            )

        except Exception as e:
            logger.error(
                "Failed to connect to Redis",
                exc_info=True,
                extra={
                    "redis_url": self._mask_credentials(self.redis_url),
                    "error": str(e),
                },
            )
            raise

    async def close(self) -> None:
        """
        Close Redis connection and cleanup resources.

        Safe to call multiple times.
        """
        if self._client is not None:
            try:
                await self._client.close()
                logger.info("Redis connection closed")
            except Exception as e:
                logger.error(
                    f"Error closing Redis connection: {e}",
                    exc_info=True,
                )
            finally:
                self._client = None
                self._connected = False

    async def health_check(self) -> bool:
        """
        Check if Redis connection is healthy.

        Returns:
            True if connection is healthy, False otherwise
        """
        if not self._connected or self._client is None:
            return False

        try:
            await self._client.ping()
            return True
        except Exception as e:
            logger.warning(
                f"Redis health check failed: {e}",
                extra={"error": str(e)},
            )
            return False

    async def reconnect(self) -> None:
        """
        Attempt to reconnect to Redis.

        Closes existing connection if any and creates a new one.
        """
        logger.info("Attempting Redis reconnection")
        await self.close()
        await self.connect()

    def get_client(self) -> Any:
        """
        Get Redis client instance.

        Returns:
            Redis client (redis.asyncio.Redis)

        Raises:
            RuntimeError: If not connected
        """
        if not self._connected or self._client is None:
            raise RuntimeError(
                "Redis client not connected. Call connect() first."
            )

        return self._client

    @property
    def is_connected(self) -> bool:
        """
        Check if connection is established.

        Returns:
            True if connected, False otherwise
        """
        return self._connected and self._client is not None

    def _mask_credentials(self, url: str) -> str:
        """
        Mask credentials in Redis URL for logging.

        Args:
            url: Redis URL potentially containing credentials

        Returns:
            Masked URL safe for logging
        """
        try:
            from urllib.parse import urlparse, urlunparse

            parsed = urlparse(url)
            if parsed.password:
                netloc = f"{parsed.username}:****@{parsed.hostname}"
                if parsed.port:
                    netloc += f":{parsed.port}"
                masked = parsed._replace(netloc=netloc)
                return urlunparse(masked)
            return url
        except Exception:
            return "redis://****"
