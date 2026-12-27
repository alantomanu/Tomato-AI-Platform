"""Composition for auth HTTP auxiliaries (Turnstile) used by v1 auth routes."""

from __future__ import annotations

from application.use_cases.commands.ensure_turnstile_verified import EnsureTurnstileVerifiedUseCase
from fastapi import Depends
from infrastructure.adapters.http.cloudflare_turnstile_adapter import (
    CloudflareTurnstileSiteverifyAdapter,
)


def _turnstile_siteverify() -> CloudflareTurnstileSiteverifyAdapter:
    return CloudflareTurnstileSiteverifyAdapter()


async def get_ensure_turnstile_verified_use_case(
    adapter: CloudflareTurnstileSiteverifyAdapter = Depends(_turnstile_siteverify),
) -> EnsureTurnstileVerifiedUseCase:
    return EnsureTurnstileVerifiedUseCase(adapter)
