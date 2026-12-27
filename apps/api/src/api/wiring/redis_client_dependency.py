"""Redis client for route-level composition (keeps ``api.api`` free of infra imports)."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from infrastructure.adapters.cache.redis_client import get_redis_client
from redis.asyncio import Redis


def get_redis_client_dependency() -> Redis:
    return get_redis_client()


RedisClientDep = Annotated[Redis, Depends(get_redis_client_dependency)]
