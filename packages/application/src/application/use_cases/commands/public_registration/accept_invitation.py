"""Accept a public invitation and complete (or update) registration."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from domain.errors.public_invitation import (
    INVALID_OR_EXPIRED_TOKEN,
    PublicInvitationDomainError,
)
from domain.ports.public_registration import AcceptPublicRegistrationCommand
from domain.services.public_invitation import (
    assert_accept_reregistration_targets_same_user,
    assert_new_invitee_not_reregistration_link,
    assert_no_duplicate_email_without_reregistration,
    assert_public_invitation_accept_window,
    parse_reregistration_intent,
    public_invitation_role_keys,
    require_non_blank_registrant_name,
)

from application.ports.public_registration_persistence import PublicRegistrationPersistencePort
from application.public_registration.persistence_records import AcceptPersistenceOutcome
from application.public_registration.token_hash import invitation_token_hash


def _now_naive_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class AcceptPublicRegistrationInvitationUseCase:
    def __init__(self, persistence: PublicRegistrationPersistencePort) -> None:
        self._p = persistence

    async def execute(self, body: AcceptPublicRegistrationCommand) -> dict[str, Any]:
        token_hash = invitation_token_hash(body.token)
        inv = await self._p.find_invitation_by_token_hash(token_hash)
        if inv is None:
            raise PublicInvitationDomainError(
                "Invalid or expired invitation token",
                reason_code=INVALID_OR_EXPIRED_TOKEN,
            )

        now = _now_naive_utc()
        assert_public_invitation_accept_window(
            status=inv.status,
            expires_at=inv.expires_at,
            now=now,
        )

        rereg, meta_uid = parse_reregistration_intent(inv.metadata)
        existing = await self._p.find_platform_user_by_email_in_tenant(tenant_id=inv.tenant_id, email=inv.email)
        assert_no_duplicate_email_without_reregistration(
            email=inv.email,
            existing_user_id=existing.id if existing is not None else None,
            rereg=rereg,
        )

        if existing is not None:
            assert_accept_reregistration_targets_same_user(
                existing_user_id=existing.id,
                metadata_existing_user_id=meta_uid,
            )
            name = require_non_blank_registrant_name(body.name)
            role_keys = public_invitation_role_keys(inv)
            outcome = await self._p.complete_accept_reregistration(
                token_hash=token_hash,
                platform_user_id=existing.id,
                new_name=name,
                role_keys=role_keys,
                accepted_at=now,
            )
            return await self._build_accept_response(
                outcome,
                message="Registration updated.",
            )

        name = require_non_blank_registrant_name(body.name)
        assert_new_invitee_not_reregistration_link(rereg=rereg)
        role_keys = public_invitation_role_keys(inv)
        outcome = await self._p.complete_accept_new_invitee(
            token_hash=token_hash,
            email=inv.email,
            invitee_name=name,
            role_keys=role_keys,
            accepted_at=now,
        )
        return await self._build_accept_response(outcome, message="Registration successful.")

    async def _build_accept_response(
        self,
        outcome: AcceptPersistenceOutcome,
        *,
        message: str,
    ) -> dict[str, Any]:
        return {
            "user_id": str(outcome.user_id),
            "email": outcome.email,
            "role": outcome.primary_role,
            "requires_facial_enrollment": False,
            "message": message,
        }
