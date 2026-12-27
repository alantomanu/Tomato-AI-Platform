"""Outbound port for Cloudflare Turnstile siteverify (no HTTP client in application)."""

from __future__ import annotations

from typing import Protocol


class TurnstileSiteverifyPort(Protocol):
    async def verify(
        self,
        *,
        secret: str,
        response_token: str,
        remote_ip: str | None,
    ) -> bool:
        """Return True only when Turnstile reports success."""
        ...
