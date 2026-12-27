"""Redis-backed single-use facial-login challenge ``jti`` (implements application port)."""

from __future__ import annotations

import time

from application.ports.facial_challenge_jti import FacialChallengeJtiPort
from redis.asyncio import Redis

KEY_PREFIX = "frp:facial_login:liveness_challenge_consumed:"


def _ttl_seconds(exp_ts: int) -> int:
    now = int(time.time())
    ttl = exp_ts - now
    if ttl < 1:
        return 1
    max_ttl = 86400 * 7
    return min(ttl, max_ttl)


class RedisFacialChallengeJtiAdapter(FacialChallengeJtiPort):
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def try_consume_once(self, *, jti: str, exp_ts: int) -> bool:
        key = f"{KEY_PREFIX}{jti}"
        ttl = _ttl_seconds(exp_ts)
        result = await self._redis.set(key, "1", nx=True, ex=ttl)
        return result is True
