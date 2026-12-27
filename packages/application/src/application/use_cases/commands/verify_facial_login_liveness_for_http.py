"""Validate facial-login liveness JSON and consume challenge ``jti`` (port-backed)."""

from __future__ import annotations

from typing import Any

from application.auth.facial_login_liveness_payload import verify_facial_login_liveness_json
from application.ports.facial_challenge_jti import FacialChallengeJtiPort


class VerifyFacialLoginLivenessForHttpUseCase:
    def __init__(self, jti_port: FacialChallengeJtiPort) -> None:
        self._jti_port = jti_port

    async def execute(
        self,
        raw: str,
        *,
        jwt_secret: str,
        jwt_algorithm: str,
    ) -> dict[str, Any]:
        return await verify_facial_login_liveness_json(
            raw,
            jwt_secret=jwt_secret,
            jwt_algorithm=jwt_algorithm,
            jti_port=self._jti_port,
        )
