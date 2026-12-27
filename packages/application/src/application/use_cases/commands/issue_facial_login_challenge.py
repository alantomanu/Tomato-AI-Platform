"""Issue facial-login liveness challenge JWT after optional Turnstile gate."""

from __future__ import annotations

from dataclasses import dataclass

from application.auth.facial_login_challenge_token import issue_facial_login_challenge_token
from application.use_cases.commands.ensure_turnstile_verified import (
    EnsureTurnstileVerifiedCommand,
    EnsureTurnstileVerifiedUseCase,
)


@dataclass(frozen=True)
class IssueFacialLoginChallengeCommand:
    turnstile_secret_key: str
    turnstile_verify_magic_link: bool
    turnstile_response_token: str
    remote_ip: str | None
    jwt_secret_key: str
    jwt_algorithm: str
    ttl_seconds: int


class IssueFacialLoginChallengeUseCase:
    def __init__(self, ensure_turnstile: EnsureTurnstileVerifiedUseCase) -> None:
        self._ensure_turnstile = ensure_turnstile

    async def execute(self, cmd: IssueFacialLoginChallengeCommand) -> tuple[str, int]:
        await self._ensure_turnstile.execute(
            EnsureTurnstileVerifiedCommand(
                turnstile_secret_key=cmd.turnstile_secret_key,
                turnstile_verify_magic_link=cmd.turnstile_verify_magic_link,
                for_magic_link=False,
                response_token=cmd.turnstile_response_token,
                remote_ip=cmd.remote_ip,
            ),
        )
        return issue_facial_login_challenge_token(
            jwt_secret=cmd.jwt_secret_key,
            jwt_algorithm=cmd.jwt_algorithm,
            ttl_seconds=cmd.ttl_seconds,
        )
