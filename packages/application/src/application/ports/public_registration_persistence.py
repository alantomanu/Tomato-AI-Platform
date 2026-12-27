"""Persistence port for public invitation registration (implementations in infrastructure)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Protocol

from application.public_registration.persistence_records import (
    AcceptPersistenceOutcome,
    InvitationPublicRecord,
    PlatformUserPublicRecord,
)


class PublicRegistrationPersistencePort(Protocol):
    async def find_invitation_by_token_hash(
        self, token_hash: str
    ) -> InvitationPublicRecord | None: ...

    async def find_platform_user_by_email_in_tenant(
        self, *, tenant_id: uuid.UUID, email: str
    ) -> PlatformUserPublicRecord | None: ...

    async def complete_accept_reregistration(
        self,
        *,
        token_hash: str,
        platform_user_id: uuid.UUID,
        new_name: str,
        role_keys: list[str],
        accepted_at: datetime,
    ) -> AcceptPersistenceOutcome: ...

    async def complete_accept_new_invitee(
        self,
        *,
        token_hash: str,
        email: str,
        invitee_name: str,
        role_keys: list[str],
        accepted_at: datetime,
    ) -> AcceptPersistenceOutcome: ...
