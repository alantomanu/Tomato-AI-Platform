"""Cloudflare Turnstile siteverify via HTTP (infrastructure)."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from application.ports.turnstile_siteverify import TurnstileSiteverifyPort

logger = logging.getLogger(__name__)

TURNSTILE_SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
DEFAULT_TIMEOUT_SECONDS = 12.0


class CloudflareTurnstileSiteverifyAdapter(TurnstileSiteverifyPort):
    async def verify(
        self,
        *,
        secret: str,
        response_token: str,
        remote_ip: str | None,
    ) -> bool:
        if not secret.strip() or not response_token.strip():
            return False

        data: dict[str, str] = {
            "secret": secret,
            "response": response_token.strip(),
        }
        if remote_ip:
            data["remoteip"] = remote_ip

        try:
            async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
                res = await client.post(TURNSTILE_SITEVERIFY_URL, data=data)
                res.raise_for_status()
                payload: dict[str, Any] = res.json()
        except (httpx.HTTPError, ValueError, TypeError) as e:
            logger.warning("turnstile_siteverify_failed: %s", e)
            return False

        if payload.get("success") is True:
            return True

        codes = payload.get("error-codes")
        logger.info("turnstile_rejected error-codes=%s", codes)
        return False
