"""Outbound port for single-use facial-login challenge ``jti`` (e.g. Redis SET NX)."""

from __future__ import annotations

from typing import Protocol


class FacialChallengeJtiPort(Protocol):
    async def try_consume_once(self, *, jti: str, exp_ts: int) -> bool:
        """Return True if this is the first consumption of ``jti`` before expiry."""
        ...
