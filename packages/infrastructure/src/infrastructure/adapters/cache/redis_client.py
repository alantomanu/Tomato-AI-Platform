"""Async Redis client factory (URL supplied by composition root — no ``api.config``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import redis.asyncio as aioredis

if TYPE_CHECKING:
    from redis.asyncio import Redis

_redis_client: Redis | None = None
_configured_url: str | None = None


def configure_redis_url(redis_url: str) -> None:
    """Store Redis URL for lazy client creation (call from API/worker startup)."""
    global _configured_url
    _configured_url = redis_url


def create_redis_client(redis_url: str) -> Redis:
    """Create a new async Redis client for the given URL."""
    return aioredis.from_url(
        redis_url,
        encoding="utf-8",
        decode_responses=True,
        max_connections=50,
        socket_connect_timeout=5,
        socket_keepalive=True,
        health_check_interval=30,
    )


def get_redis_client() -> Redis:
    """Return process-global Redis client (``configure_redis_url`` must run first)."""
    global _redis_client
    if _configured_url is None:
        msg = "Redis is not configured; call configure_redis_url() during application startup"
        raise RuntimeError(msg)
    if _redis_client is None:
        _redis_client = create_redis_client(_configured_url)
    return _redis_client


async def init_redis(redis_url: str) -> None:
    """Configure URL and verify connectivity."""
    configure_redis_url(redis_url)
    client = get_redis_client()
    await client.ping()


async def close_redis() -> None:
    """Close global Redis client."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.close()
        _redis_client = None
