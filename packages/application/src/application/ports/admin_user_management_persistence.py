"""Inbound persistence port for admin user / invitation data (implementations live in infrastructure)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Protocol

from application.admin_user_management.persistence_records import (
    InvitationAdminRecord,
    NewInvitationPayload,
    PlatformUserAdminRecord,
)


class InvitationAuthProtocol(Protocol):
    """Minimal auth settings needed to enqueue invitation emails."""

    invitation_accept_base_url: str | None
    admin_invitation_accept_base_url: str | None


class AdminUserManagementPersistencePort(Protocol):
    async def summary_counts(self) -> tuple[int, int, int]:
        """Return ``(total_users, users_with_admin_or_super_admin, pending_invitations)``."""

    async def list_platform_users_for_admin(
        self,
        *,
        search: str | None,
        role_filter_lowercase: str | None,
    ) -> list[PlatformUserAdminRecord]: ...

    async def role_keys_by_user_ids(self, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
        ...

    async def get_platform_user(self, user_id: uuid.UUID) -> PlatformUserAdminRecord | None: ...

    async def set_assessment_demo_user(self, user_id: uuid.UUID, value: bool) -> None: ...

    async def role_keys_for_user(self, user_id: uuid.UUID) -> list[str]: ...

    async def replace_platform_roles_and_commit(
        self, user_id: uuid.UUID, role_keys: list[str]
    ) -> None: ...

    async def count_super_admin_role_assignments_globally(self) -> int: ...

    async def delete_sessions_and_platform_user_commit(self, user_id: uuid.UUID) -> None: ...

    async def revoke_pending_invitations_for_email(
        self,
        *,
        tenant_id: uuid.UUID,
        email_norm: str,
        revoked_by: str,
        reason: str,
    ) -> None: ...

    async def insert_pending_invitation(self, payload: NewInvitationPayload) -> None: ...

    async def enqueue_invitation_email(
        self,
        *,
        recipient_email: str,
        raw_token: str,
        expires_at: datetime,
        invitation_roles: list[str],
    ) -> None: ...

    async def count_platform_users_with_email_in_tenant(self, tenant_id: uuid.UUID, email_norm: str) -> int: ...

    async def count_pending_invitations_for_email_in_tenant(
        self, tenant_id: uuid.UUID, email_norm: str
    ) -> int: ...

    async def list_invitations_sorted(self, status_filter: str) -> list[InvitationAdminRecord]: ...

    async def get_invitation_record(self, invitation_id: str) -> InvitationAdminRecord | None: ...

    async def update_pending_invitation_roles_and_commit(
        self,
        invitation_id: str,
        roles: list[str],
    ) -> InvitationAdminRecord | None: ...

    async def resend_invitation_apply_token_enqueue(
        self,
        invitation_id: str,
        *,
        token_hash: str,
        expires_at: datetime,
        raw_token: str,
    ) -> InvitationAdminRecord | None: ...

    async def cancel_pending_invitation_and_commit(
        self,
        invitation_id: str,
        session_user_id: str,
    ) -> InvitationAdminRecord | None: ...
