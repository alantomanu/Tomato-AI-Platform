"""Server-issued signed challenge (JWT) for face-login liveness payloads."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import jwt
from jwt.exceptions import InvalidTokenError

FACIAL_LOGIN_LIVENESS_CHALLENGE_PURPOSE = "facial_login_liveness_challenge"


def issue_facial_login_challenge_token(
    *,
    jwt_secret: str,
    jwt_algorithm: str,
    ttl_seconds: int,
) -> tuple[str, int]:
    """Mint a short-lived HS256 JWT bound to face-login liveness."""
    if ttl_seconds < 60:
        msg = "ttl_seconds must be at least 60"
        raise ValueError(msg)
    now = datetime.now(UTC)
    exp = now + timedelta(seconds=ttl_seconds)
    payload = {
        "purpose": FACIAL_LOGIN_LIVENESS_CHALLENGE_PURPOSE,
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, jwt_secret, algorithm=jwt_algorithm)
    expires_at_ms = int(exp.timestamp() * 1000)
    return token, expires_at_ms


def decode_and_validate_challenge_token(
    token: str,
    *,
    jwt_secret: str,
    jwt_algorithm: str,
) -> dict[str, str | int]:
    """Verify signature and expiry; ensure purpose and jti."""
    try:
        payload = jwt.decode(
            token,
            jwt_secret,
            algorithms=[jwt_algorithm],
            options={"verify_exp": True},
        )
    except InvalidTokenError as e:
        raise ValueError("liveness_challenge_invalid_jwt") from e

    if payload.get("purpose") != FACIAL_LOGIN_LIVENESS_CHALLENGE_PURPOSE:
        raise ValueError("liveness_challenge_wrong_purpose")

    jti = payload.get("jti")
    if not jti or not isinstance(jti, str):
        raise ValueError("liveness_challenge_missing_jti")

    exp = payload.get("exp")
    if not isinstance(exp, int):
        raise ValueError("liveness_challenge_missing_exp")

    return {"jti": jti, "exp": exp}
