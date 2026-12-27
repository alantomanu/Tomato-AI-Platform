"""Load public invitation details for the accept-invitation UI."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from domain.errors.public_invitation import INVITATION_NOT_FOUND, PublicInvitationDomainError
from domain.services.public_invitation import public_invitation_detail_view

from application.ports.public_registration_persistence import PublicRegistrationPersistencePort
from application.public_registration.token_hash import invitation_token_hash


def _now_naive_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class GetPublicInvitationDetailsUseCase:
    def __init__(self, persistence: PublicRegistrationPersistencePort) -> None:
        self._p = persistence

    async def execute(self, token: str) -> dict[str, Any]:
        token_hash = invitation_token_hash(token)
        inv = await self._p.find_invitation_by_token_hash(token_hash)
        if inv is None:
            raise PublicInvitationDomainError(
                "Invitation not found",
                reason_code=INVITATION_NOT_FOUND,
            )

        now = _now_naive_utc()
        return public_invitation_detail_view(rec=inv, now=now)
