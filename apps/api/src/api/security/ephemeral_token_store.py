"""Redis-backed ownership and revocation for ephemeral (browser) API tokens."""

from __future__ import annotations

from infrastructure.adapters.cache.redis_client import get_redis_client

_OWNER_KEY = "ephem:owner:{jti}"
_REVOKE_KEY = "ephem:revoked:{jti}"


async def register_ephemeral_owner(jti: str, client_id: str, ttl_seconds: int) -> None:
    """Bind ``jti`` to ``client_id`` until the token would expire (used for scoped revoke)."""
    ex = max(int(ttl_seconds), 60)
    client = get_redis_client()
    await client.set(_OWNER_KEY.format(jti=jti), client_id, ex=ex)


async def get_ephemeral_owner(jti: str) -> str | None:
    client = get_redis_client()
    return await client.get(_OWNER_KEY.format(jti=jti))


async def mark_ephemeral_jti_revoked(jti: str, ttl_seconds: int) -> None:
    """Record ``jti`` as revoked until TTL elapses (cover max residual token lifetime)."""
    ex = max(int(ttl_seconds), 60)
    client = get_redis_client()
    await client.set(_REVOKE_KEY.format(jti=jti), "1", ex=ex)


async def is_ephemeral_jti_revoked(jti: str) -> bool:
    client = get_redis_client()
    return bool(await client.exists(_REVOKE_KEY.format(jti=jti)))
