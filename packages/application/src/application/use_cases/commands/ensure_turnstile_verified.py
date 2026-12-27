"""Server-side Turnstile verification when configured (auth HTTP flows)."""

from __future__ import annotations

from dataclasses import dataclass

from application.ports.turnstile_siteverify import TurnstileSiteverifyPort


@dataclass(frozen=True)
class EnsureTurnstileVerifiedCommand:
    turnstile_secret_key: str
    turnstile_verify_magic_link: bool
    for_magic_link: bool
    response_token: str
    remote_ip: str | None


class EnsureTurnstileVerifiedUseCase:
    def __init__(self, siteverify: TurnstileSiteverifyPort) -> None:
        self._siteverify = siteverify

    async def execute(self, cmd: EnsureTurnstileVerifiedCommand) -> None:
        secret = (cmd.turnstile_secret_key or "").strip()
        if not secret:
            return
        if cmd.for_magic_link and not cmd.turnstile_verify_magic_link:
            return
        if not (cmd.response_token or "").strip():
            raise ValueError("turnstile_token_required")
        ok = await self._siteverify.verify(
            secret=secret,
            response_token=cmd.response_token.strip(),
            remote_ip=cmd.remote_ip,
        )
        if not ok:
            raise ValueError("turnstile_verification_failed")
