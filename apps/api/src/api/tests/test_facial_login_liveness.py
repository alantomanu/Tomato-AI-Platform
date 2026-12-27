"""Tests for face-login liveness JSON validation."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from application.auth.facial_login_challenge_token import issue_facial_login_challenge_token
from application.auth.facial_login_liveness_payload import (
    FACIAL_LOGIN_LIVENESS_FLOW,
    verify_facial_login_liveness_json,
)
from infrastructure.adapters.cache.redis_facial_challenge_jti_adapter import (
    RedisFacialChallengeJtiAdapter,
)

_JWT_SECRET = "test-liveness-challenge-secret"
_JWT_ALG = "HS256"


@pytest.fixture
def redis_mock() -> AsyncMock:
    redis = AsyncMock()
    redis.set = AsyncMock(return_value=True)
    return redis


@pytest.fixture
def challenge_token() -> str:
    token, _exp = issue_facial_login_challenge_token(
        jwt_secret=_JWT_SECRET,
        jwt_algorithm=_JWT_ALG,
        ttl_seconds=600,
    )
    return token


def _sample(
    t: float,
    score: float = 0.92,
    box_cx: float = 0.5,
    box_cy: float = 0.5,
    nose_x: float | None = 0.5,
    nose_y: float | None = 0.52,
) -> dict:
    return {
        "t": t,
        "score": score,
        "box_cx": box_cx,
        "box_cy": box_cy,
        "nose_x": nose_x,
        "nose_y": nose_y,
    }


def _payload(
    challenge_token: str,
    samples: list[dict] | None = None,
    *,
    cx_motion: bool = True,
) -> dict:
    started = 1000.0
    ended = started + 3200.0
    base = [
        _sample(started + i * 110, box_cx=0.5 + (0.02 * i if cx_motion else 0.0))
        for i in range(25)
    ]
    if samples:
        for i, s in enumerate(samples):
            if i < len(base):
                base[i] = {**base[i], **s}
    return {
        "challenge_token": challenge_token,
        "schema_version": 1,
        "flow": FACIAL_LOGIN_LIVENESS_FLOW,
        "started_at_ms": started,
        "ended_at_ms": ended,
        "video_width": 640,
        "video_height": 480,
        "samples": base,
    }


async def _verify(raw_dict: dict, redis_mock: AsyncMock) -> dict:
    port = RedisFacialChallengeJtiAdapter(redis_mock)
    return await verify_facial_login_liveness_json(
        json.dumps(raw_dict),
        jwt_secret=_JWT_SECRET,
        jwt_algorithm=_JWT_ALG,
        jti_port=port,
    )


def test_verify_accepts_valid_payload(challenge_token: str, redis_mock: AsyncMock) -> None:
    meta = asyncio.run(_verify(_payload(challenge_token), redis_mock))
    assert meta["liveness_ok"] is True
    assert meta["sample_count"] == 25
    redis_mock.set.assert_awaited_once()


def test_verify_rejects_short_duration(challenge_token: str, redis_mock: AsyncMock) -> None:
    p = _payload(challenge_token)
    p["ended_at_ms"] = p["started_at_ms"] + 500
    with pytest.raises(ValueError, match="liveness_duration_short"):
        asyncio.run(_verify(p, redis_mock))
    redis_mock.set.assert_not_awaited()


def test_verify_rejects_low_motion(challenge_token: str, redis_mock: AsyncMock) -> None:
    p = _payload(challenge_token, cx_motion=False)
    for s in p["samples"]:
        s["box_cx"] = 0.5
        s["box_cy"] = 0.5
        s["nose_x"] = 0.5
    with pytest.raises(ValueError, match="liveness_insufficient_motion"):
        asyncio.run(_verify(p, redis_mock))
    redis_mock.set.assert_not_awaited()


def test_verify_rejects_low_score(challenge_token: str, redis_mock: AsyncMock) -> None:
    p = _payload(challenge_token)
    p["samples"][10]["score"] = 0.1
    with pytest.raises(ValueError, match="liveness_low_face_score"):
        asyncio.run(_verify(p, redis_mock))
    redis_mock.set.assert_not_awaited()


def test_verify_rejects_reused_challenge(challenge_token: str) -> None:
    redis = AsyncMock()
    redis.set = AsyncMock(side_effect=[True, None])
    p = _payload(challenge_token)
    asyncio.run(_verify(p, redis))
    with pytest.raises(ValueError, match="liveness_challenge_reused"):
        asyncio.run(_verify(p, redis))
    assert redis.set.await_count == 2


def test_verify_rejects_invalid_challenge_jwt(challenge_token: str, redis_mock: AsyncMock) -> None:
    p = _payload(challenge_token)
    p["challenge_token"] = "not.a.valid.jwt.token.string.for.sure.xxxx"
    with pytest.raises(ValueError, match="liveness_challenge_invalid_jwt"):
        asyncio.run(_verify(p, redis_mock))
    redis_mock.set.assert_not_awaited()
