"""JWT token generation and validation (composition root supplies signing policy)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import jwt
from jwt.exceptions import InvalidTokenError


@dataclass(frozen=True, slots=True)
class JwtAuthPolicy:
    """JWT signing and lifetime parameters (map from service settings at the API boundary)."""

    secret_key: str
    algorithm: str
    access_token_expire_minutes: int
    refresh_token_expire_days: int


class JWTPayload:
    """Structured JWT payload."""

    def __init__(
        self,
        sub: str,
        email: str,
        session_id: str,
        token_type: str,
        iat: datetime,
        exp: datetime,
        jti: str | None = None,
    ) -> None:
        self.sub = sub
        self.email = email
        self.session_id = session_id
        self.token_type = token_type
        self.iat = iat
        self.exp = exp
        self.jti = jti or str(uuid.uuid4())

    def to_dict(self) -> dict[str, Any]:
        return {
            "sub": self.sub,
            "email": self.email,
            "session_id": self.session_id,
            "type": self.token_type,
            "iat": int(self.iat.timestamp()),
            "exp": int(self.exp.timestamp()),
            "jti": self.jti,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JWTPayload:
        return cls(
            sub=data["sub"],
            email=data["email"],
            session_id=data["session_id"],
            token_type=data["type"],
            iat=datetime.fromtimestamp(data["iat"]),
            exp=datetime.fromtimestamp(data["exp"]),
            jti=data["jti"],
        )


class JWTHandler:
    """HMAC-signed JWT access/refresh tokens."""

    def __init__(self, auth_policy: JwtAuthPolicy) -> None:
        self.auth_policy = auth_policy
        self.secret_key = auth_policy.secret_key
        self.algorithm = auth_policy.algorithm

    def create_access_token(
        self,
        platform_user_id: str,
        email: str,
        session_id: str,
        expires_delta: timedelta | None = None,
    ) -> str:
        if expires_delta is None:
            expires_delta = timedelta(minutes=self.auth_policy.access_token_expire_minutes)

        now = datetime.utcnow()
        payload = JWTPayload(
            sub=platform_user_id,
            email=email,
            session_id=session_id,
            token_type="access",
            iat=now,
            exp=now + expires_delta,
        )

        return jwt.encode(payload.to_dict(), self.secret_key, algorithm=self.algorithm)

    def create_refresh_token(
        self,
        platform_user_id: str,
        session_id: str,
        expires_delta: timedelta | None = None,
    ) -> str:
        if expires_delta is None:
            expires_delta = timedelta(days=self.auth_policy.refresh_token_expire_days)

        now = datetime.utcnow()
        payload = JWTPayload(
            sub=platform_user_id,
            email="",
            session_id=session_id,
            token_type="refresh",
            iat=now,
            exp=now + expires_delta,
        )

        return jwt.encode(payload.to_dict(), self.secret_key, algorithm=self.algorithm)

    def decode_token(self, token: str) -> JWTPayload | None:
        try:
            payload_dict = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={"verify_exp": True},
            )
            return JWTPayload.from_dict(payload_dict)
        except InvalidTokenError:
            return None

    def verify_token(self, token: str, token_type: str) -> JWTPayload | None:
        payload = self.decode_token(token)
        if payload and payload.token_type == token_type:
            return payload
        return None

    def extract_session_id(self, token: str) -> str | None:
        try:
            payload_dict = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={"verify_exp": False},
            )
            return payload_dict.get("session_id")
        except InvalidTokenError:
            return None


def create_cookie_header(
    name: str,
    value: str,
    max_age: int,
    path: str = "/",
    secure: bool = True,
    httponly: bool = True,
    samesite: str = "strict",
) -> str:
    cookie_parts = [
        f"{name}={value}",
        f"Max-Age={max_age}",
        f"Path={path}",
    ]

    if httponly:
        cookie_parts.append("HttpOnly")

    if secure:
        cookie_parts.append("Secure")

    if samesite:
        cookie_parts.append(f"SameSite={samesite.capitalize()}")

    return "; ".join(cookie_parts)
