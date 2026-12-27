"""Parse and validate face-login liveness JSON (motion timeline); JTI consumption is a port."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from application.auth.facial_login_challenge_token import decode_and_validate_challenge_token
from application.ports.facial_challenge_jti import FacialChallengeJtiPort

FACIAL_LOGIN_LIVENESS_FLOW = "facial_login_head_motion_v1"
MIN_DURATION_MS = 2600.0
MAX_DURATION_MS = 90_000.0
MIN_SAMPLES = 20
MAX_SAMPLES = 100
MIN_SCORE = 0.72
MIN_BOX_CX_RANGE = 0.048
MIN_BOX_CY_RANGE = 0.036
MIN_NOSE_X_RANGE = 0.032
MIN_VIDEO_EDGE = 32
MAX_JSON_BYTES = 256_000


class LivenessSample(BaseModel):
    t: float
    score: float
    box_cx: float = Field(ge=0.0, le=1.0)
    box_cy: float = Field(ge=0.0, le=1.0)
    nose_x: float | None = Field(default=None, ge=0.0, le=1.0)
    nose_y: float | None = Field(default=None, ge=0.0, le=1.0)


class LivenessPayload(BaseModel):
    challenge_token: str = Field(min_length=32)
    schema_version: int
    flow: str
    started_at_ms: float
    ended_at_ms: float
    video_width: int = Field(ge=MIN_VIDEO_EDGE)
    video_height: int = Field(ge=MIN_VIDEO_EDGE)
    samples: list[LivenessSample] = Field(min_length=MIN_SAMPLES, max_length=MAX_SAMPLES)


async def verify_facial_login_liveness_json(
    raw: str,
    *,
    jwt_secret: str,
    jwt_algorithm: str,
    jti_port: FacialChallengeJtiPort,
) -> dict[str, Any]:
    """Parse and validate liveness JSON; consumes challenge ``jti`` via port on success."""
    if len(raw.encode("utf-8")) > MAX_JSON_BYTES:
        raise ValueError("liveness_payload_too_large")

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError("liveness_invalid_json") from e

    if not isinstance(data, dict):
        raise ValueError("liveness_invalid_shape")

    try:
        payload = LivenessPayload.model_validate(data)
    except ValidationError as e:
        raise ValueError("liveness_invalid_payload") from e

    challenge = decode_and_validate_challenge_token(
        payload.challenge_token,
        jwt_secret=jwt_secret,
        jwt_algorithm=jwt_algorithm,
    )
    jti = str(challenge["jti"])
    exp_ts = int(challenge["exp"])

    if payload.schema_version != 1:
        raise ValueError("liveness_unsupported_schema")
    if payload.flow != FACIAL_LOGIN_LIVENESS_FLOW:
        raise ValueError("liveness_unsupported_flow")

    duration = payload.ended_at_ms - payload.started_at_ms
    if duration < MIN_DURATION_MS:
        raise ValueError("liveness_duration_short")
    if duration > MAX_DURATION_MS:
        raise ValueError("liveness_duration_long")

    for s in payload.samples:
        if s.score < MIN_SCORE:
            raise ValueError("liveness_low_face_score")

    min_cx = min(s.box_cx for s in payload.samples)
    max_cx = max(s.box_cx for s in payload.samples)
    min_cy = min(s.box_cy for s in payload.samples)
    max_cy = max(s.box_cy for s in payload.samples)
    range_cx = max_cx - min_cx
    range_cy = max_cy - min_cy

    nose_xs = [s.nose_x for s in payload.samples if s.nose_x is not None and s.nose_y is not None]
    range_nx = 0.0
    if len(nose_xs) >= MIN_SAMPLES:
        range_nx = max(nose_xs) - min(nose_xs)

    motion_ok = (
        range_cx >= MIN_BOX_CX_RANGE
        or range_cy >= MIN_BOX_CY_RANGE
        or range_nx >= MIN_NOSE_X_RANGE
    )
    if not motion_ok:
        raise ValueError("liveness_insufficient_motion")

    times = [s.t for s in payload.samples]
    if times != sorted(times):
        raise ValueError("liveness_samples_out_of_order")

    consumed = await jti_port.try_consume_once(jti=jti, exp_ts=exp_ts)
    if not consumed:
        raise ValueError("liveness_challenge_reused")

    return {
        "liveness_ok": True,
        "flow": payload.flow,
        "sample_count": len(payload.samples),
        "duration_ms": round(duration, 1),
        "challenge_jti_prefix": jti[:8],
    }
