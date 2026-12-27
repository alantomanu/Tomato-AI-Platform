"""
Tests for RedisConnectionManager.

Tests connection lifecycle, health checks, and error handling.
"""

import pytest

from infrastructure.adapters.eventing.redis.connection import RedisConnectionManager


class TestRedisConnectionManager:
    """Test Redis connection management."""

    def test_initialization(self) -> None:
        """Test connection manager initialization."""
        manager = RedisConnectionManager(
            redis_url="redis://localhost:6379/0",
            max_connections=100,
            socket_timeout=10.0,
        )

        assert manager.redis_url == "redis://localhost:6379/0"
        assert manager.max_connections == 100
        assert manager.socket_timeout == 10.0
        assert manager.is_connected is False

    @pytest.mark.skip(reason="Requires Redis connection")
    async def test_connect(self) -> None:
        """Test establishing connection."""
        manager = RedisConnectionManager(redis_url="redis://localhost:6379/0")

        await manager.connect()

        assert manager.is_connected is True
        client = manager.get_client()
        assert client is not None

        await manager.close()

    @pytest.mark.skip(reason="Requires Redis connection")
    async def test_connect_idempotent(self) -> None:
        """Test that multiple connect calls are safe."""
        manager = RedisConnectionManager(redis_url="redis://localhost:6379/0")

        await manager.connect()
        await manager.connect()  # Should not fail

        assert manager.is_connected is True

        await manager.close()

    @pytest.mark.skip(reason="Requires Redis connection")
    async def test_close_idempotent(self) -> None:
        """Test that multiple close calls are safe."""
        manager = RedisConnectionManager(redis_url="redis://localhost:6379/0")

        await manager.connect()
        await manager.close()
        await manager.close()  # Should not fail

        assert manager.is_connected is False

    def test_get_client_without_connection(self) -> None:
        """Test that getting client before connect raises error."""
        manager = RedisConnectionManager(redis_url="redis://localhost:6379/0")

        with pytest.raises(RuntimeError, match="not connected"):
            manager.get_client()

    @pytest.mark.skip(reason="Requires Redis connection")
    async def test_health_check_healthy(self) -> None:
        """Test health check when connection is healthy."""
        manager = RedisConnectionManager(redis_url="redis://localhost:6379/0")

        await manager.connect()

        is_healthy = await manager.health_check()
        assert is_healthy is True

        await manager.close()

    async def test_health_check_not_connected(self) -> None:
        """Test health check when not connected."""
        manager = RedisConnectionManager(redis_url="redis://localhost:6379/0")

        is_healthy = await manager.health_check()
        assert is_healthy is False

    def test_mask_credentials(self) -> None:
        """Test credential masking in URLs."""
        manager = RedisConnectionManager(redis_url="redis://localhost:6379/0")

        masked = manager._mask_credentials("redis://user:password@localhost:6379/0")
        assert "password" not in masked
        assert "****" in masked

        # URL without password should remain unchanged
        no_pass = manager._mask_credentials("redis://localhost:6379/0")
        assert "redis://localhost:6379/0" == no_pass
