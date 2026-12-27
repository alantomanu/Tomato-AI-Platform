"""Re-export liveness verification with a Redis client (legacy); prefer application use cases."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from application.auth.facial_login_liveness_payload import (
    FACIAL_LOGIN_LIVENESS_FLOW,
)
from application.auth.facial_login_liveness_payload import (
    verify_facial_login_liveness_json as _verify_with_port,
)
from infrastructure.adapters.cache.redis_facial_challenge_jti_adapter import (
    RedisFacialChallengeJtiAdapter,
)

if TYPE_CHECKING:
    from redis.asyncio import Redis

__all__ = ["FACIAL_LOGIN_LIVENESS_FLOW", "verify_facial_login_liveness_json"]


async def verify_facial_login_liveness_json(
    raw: str,
    *,
    jwt_secret: str,
    jwt_algorithm: str,
    redis: Redis,
) -> dict[str, Any]:
    port = RedisFacialChallengeJtiAdapter(redis)
    return await _verify_with_port(
        raw,
        jwt_secret=jwt_secret,
        jwt_algorithm=jwt_algorithm,
        jti_port=port,
    )
