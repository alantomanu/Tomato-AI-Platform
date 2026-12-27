"""Issue short-lived access JWTs after session creation (application boundary)."""

from __future__ import annotations

from typing import Protocol


class JwtAccessTokenIssuer(Protocol):
    def generate_jwt(
        self,
        user_id: str,
        role: str,
        session_id: str,
        expires_in_seconds: int,
    ) -> str:
        ...
