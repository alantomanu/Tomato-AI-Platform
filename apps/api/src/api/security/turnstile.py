"""Re-exports for legacy imports; HTTP siteverify lives in infrastructure."""

from __future__ import annotations

from application.use_cases.commands.ensure_turnstile_verified import (
    EnsureTurnstileVerifiedCommand,
    EnsureTurnstileVerifiedUseCase,
)
from fastapi import HTTPException, Request, status
from infrastructure.adapters.http.cloudflare_turnstile_adapter import (
    CloudflareTurnstileSiteverifyAdapter,
)

from api.config.settings import BackendAPISettings

__all__ = ["require_turnstile_if_configured", "verify_turnstile_response"]


async def verify_turnstile_response(
    *,
    secret: str,
    response_token: str,
    remote_ip: str | None = None,
) -> bool:
    adapter = CloudflareTurnstileSiteverifyAdapter()
    return await adapter.verify(secret=secret, response_token=response_token, remote_ip=remote_ip)


async def require_turnstile_if_configured(
    settings: BackendAPISettings,
    request: Request,
    token: str,
    *,
    for_magic_link: bool,
) -> None:
    """Deprecated for new code: prefer :class:`EnsureTurnstileVerifiedUseCase` from wiring."""
    uc = EnsureTurnstileVerifiedUseCase(CloudflareTurnstileSiteverifyAdapter())
    try:
        await uc.execute(
            EnsureTurnstileVerifiedCommand(
                turnstile_secret_key=settings.turnstile_secret_key,
                turnstile_verify_magic_link=settings.turnstile_verify_magic_link,
                for_magic_link=for_magic_link,
                response_token=token,
                remote_ip=request.client.host if request.client else None,
            ),
        )
    except ValueError as e:
        code = str(e)
        if code == "turnstile_token_required":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Complete the security verification and try again.",
            ) from e
        if code == "turnstile_verification_failed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Security verification failed. Please try again.",
            ) from e
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=code) from e
