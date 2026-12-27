"""Admin user and invitation management — business rules; persistence via port."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from domain.errors.admin_user_management import (
    CANNOT_CHANGE_OWN_ROLES,
    CANNOT_DELETE_LAST_SUPER_ADMIN,
    CANNOT_DELETE_OWN_ACCOUNT,
    EMAIL_PENDING_INVITATION,
    EMAIL_USER_EXISTS,
    INVALID_ROLE_ASSIGNMENT,
    INVALID_ROLES,
    INVALID_USER_ID,
    INVITATION_NOT_FOUND,
    INVITATION_NOT_PENDING_CANCEL,
    INVITATION_NOT_PENDING_EDIT,
    INVITATION_NOT_PENDING_RESEND,
    USER_NOT_FOUND,
    AdminUserManagementDomainError,
)
from domain.platform_roles import normalize_stored_platform_roles
from shared.tenant_ids import DEFAULT_TENANT_ID

from application.admin_user_management.persistence_records import (
    NewInvitationPayload,
    PlatformUserAdminRecord,
)
from application.admin_user_management.schemas import (
    ALLOWED_ROLES,
    AdminInvitationListResponse,
    AdminInvitationRow,
    AdminUserListResponse,
    AdminUserRow,
    CreateInvitationBody,
    CreateInvitationResponse,
    ReregisterInvitationBody,
    UserManagementSummaryResponse,
    normalize_roles_values,
    roles_from_jsonb,
)
from application.ports.admin_user_management_persistence import AdminUserManagementPersistencePort


def _normalize_roles(raw: list[str]) -> list[str]:
    try:
        return normalize_roles_values(raw)
    except ValueError as e:
        raise AdminUserManagementDomainError(str(e), reason_code=INVALID_ROLES) from e


def _invitation_to_row(rec: object) -> AdminInvitationRow:
    """Map a neutral invitation record to the HTTP-facing row model."""
    r = roles_from_jsonb(getattr(rec, "roles_value"))
    return AdminInvitationRow(
        id=getattr(rec, "id"),
        email=getattr(rec, "email"),
        invitee_name=getattr(rec, "invitee_name"),
        roles=sorted(set(r)),
        status=getattr(rec, "status"),
        invited_on=getattr(rec, "created_at").isoformat(),
        expires_at=getattr(rec, "expires_at").isoformat(),
    )


def _platform_user_to_admin_row(
    f: PlatformUserAdminRecord,
    *,
    role_keys: list[str],
) -> AdminUserRow:
    merged = normalize_stored_platform_roles(role_keys)
    return AdminUserRow(
        id=str(f.id),
        name=f.name,
        email=f.email,
        roles=sorted(set(merged)),
        status=f.status,
        invited_on=f.created_at.isoformat() if f.created_at else "",
        last_active=f.last_login_at.isoformat() if f.last_login_at else None,
        assessment_demo_user=f.assessment_demo_user,
    )


def _now_naive_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class AdminUserManagementOperationsUseCase:
    def __init__(self, persistence: AdminUserManagementPersistencePort) -> None:
        self._p = persistence

    async def _actor_tenant_id(self, session_user_id: str) -> uuid.UUID:
        try:
            uid = uuid.UUID(session_user_id)
        except ValueError:
            return DEFAULT_TENANT_ID
        rec = await self._p.get_platform_user(uid)
        return rec.tenant_id if rec is not None else DEFAULT_TENANT_ID

    async def get_user_management_summary(self) -> UserManagementSummaryResponse:
        total, adminish, pending = await self._p.summary_counts()
        return UserManagementSummaryResponse(
            total_users=total,
            users_with_admin_role=adminish,
            pending_invitations=pending,
        )

    async def list_users(
        self,
        *,
        search: str | None,
        role: str | None,
    ) -> AdminUserListResponse:
        rlow = role.strip().lower() if role and role.strip() else None
        role_filter = rlow if rlow in ALLOWED_ROLES else None
        rows = await self._p.list_platform_users_for_admin(search=search, role_filter_lowercase=role_filter)
        role_map = await self._p.role_keys_by_user_ids([f.id for f in rows])
        users = [_platform_user_to_admin_row(f, role_keys=role_map.get(f.id, [])) for f in rows]
        return AdminUserListResponse(users=users)

    async def update_user_roles(
        self, *, user_id: str, roles_raw: list[str], session_user_id: str
    ) -> AdminUserRow:
        roles = _normalize_roles(roles_raw)
        try:
            uid = uuid.UUID(user_id)
        except ValueError as e:
            raise AdminUserManagementDomainError(
                "Invalid user id.",
                reason_code=INVALID_USER_ID,
            ) from e

        if str(uid) == session_user_id:
            raise AdminUserManagementDomainError(
                "You cannot change your own roles.",
                reason_code=CANNOT_CHANGE_OWN_ROLES,
            )

        platform_user = await self._p.get_platform_user(uid)
        if platform_user is None:
            raise AdminUserManagementDomainError(
                "User not found.",
                reason_code=USER_NOT_FOUND,
            )

        try:
            await self._p.replace_platform_roles_and_commit(uid, roles)
        except ValueError as e:
            raise AdminUserManagementDomainError(str(e), reason_code=INVALID_ROLE_ASSIGNMENT) from e

        platform_user = await self._p.get_platform_user(uid)
        if platform_user is None:
            raise AdminUserManagementDomainError(
                "User not found.",
                reason_code=USER_NOT_FOUND,
            )
        stored = await self._p.role_keys_for_user(uid)
        return _platform_user_to_admin_row(platform_user, role_keys=stored)

    async def set_assessment_demo_user(
        self, *, user_id: str, assessment_demo_user: bool
    ) -> AdminUserRow:
        try:
            uid = uuid.UUID(user_id)
        except ValueError as e:
            raise AdminUserManagementDomainError(
                "Invalid user id.",
                reason_code=INVALID_USER_ID,
            ) from e

        platform_user = await self._p.get_platform_user(uid)
        if platform_user is None:
            raise AdminUserManagementDomainError(
                "User not found.",
                reason_code=USER_NOT_FOUND,
            )

        await self._p.set_assessment_demo_user(uid, assessment_demo_user)

        platform_user = await self._p.get_platform_user(uid)
        if platform_user is None:
            raise AdminUserManagementDomainError(
                "User not found.",
                reason_code=USER_NOT_FOUND,
            )
        stored = await self._p.role_keys_for_user(uid)
        return _platform_user_to_admin_row(platform_user, role_keys=stored)

    async def delete_user(self, *, user_id: str, session_user_id: str) -> None:
        try:
            uid = uuid.UUID(user_id)
        except ValueError as e:
            raise AdminUserManagementDomainError(
                "Invalid user id.",
                reason_code=INVALID_USER_ID,
            ) from e

        if str(uid) == session_user_id:
            raise AdminUserManagementDomainError(
                "You cannot delete your own account.",
                reason_code=CANNOT_DELETE_OWN_ACCOUNT,
            )

        platform_user = await self._p.get_platform_user(uid)
        if platform_user is None:
            raise AdminUserManagementDomainError(
                "User not found.",
                reason_code=USER_NOT_FOUND,
            )

        keys = await self._p.role_keys_for_user(uid)
        if "super_admin" in keys:
            total_super = await self._p.count_super_admin_role_assignments_globally()
            if total_super <= 1:
                raise AdminUserManagementDomainError(
                    "Cannot delete the last super administrator.",
                    reason_code=CANNOT_DELETE_LAST_SUPER_ADMIN,
                )

        await self._p.delete_sessions_and_platform_user_commit(uid)

    async def create_reregister_invitation(
        self,
        *,
        user_id: str,
        body: ReregisterInvitationBody,
        session_user_id: str,
    ) -> CreateInvitationResponse:
        try:
            uid = uuid.UUID(user_id)
        except ValueError as e:
            raise AdminUserManagementDomainError(
                "Invalid user id.",
                reason_code=INVALID_USER_ID,
            ) from e

        platform_user = await self._p.get_platform_user(uid)
        if platform_user is None:
            raise AdminUserManagementDomainError(
                "User not found.",
                reason_code=USER_NOT_FOUND,
            )

        email_norm = str(platform_user.email).strip().lower()
        stored_roles = await self._p.role_keys_for_user(uid)
        merged = normalize_stored_platform_roles(stored_roles)
        roles = _normalize_roles(list(merged))

        await self._p.revoke_pending_invitations_for_email(
            tenant_id=platform_user.tenant_id,
            email_norm=email_norm,
            revoked_by=session_user_id,
            reason="Superseded by reregistration invitation",
        )

        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        inv_id = str(uuid.uuid4())
        now = _now_naive_utc()
        expires = now + timedelta(days=body.expires_in_days)

        await self._p.insert_pending_invitation(
            NewInvitationPayload(
                id=inv_id,
                tenant_id=platform_user.tenant_id,
                email=email_norm,
                invitee_name=platform_user.name.strip(),
                primary_role=roles[0],
                roles=roles,
                invited_by=session_user_id,
                token_hash=token_hash,
                created_at=now,
                expires_at=expires,
                metadata_json={
                    "purpose": "reregistration",
                    "existing_user_id": str(platform_user.id),
                },
            ),
        )
        await self._p.enqueue_invitation_email(
            recipient_email=email_norm,
            raw_token=token,
            expires_at=expires,
            invitation_roles=list(roles),
        )

        return CreateInvitationResponse(
            id=inv_id,
            email=email_norm,
            roles=roles,
            expires_at=expires.isoformat(),
            message=(
                "Reregistration invitation created. An email with a new link has been queued "
                "(ensure the worker is running and email is configured)."
            ),
        )

    async def list_invitations(self, *, status_filter: str) -> AdminInvitationListResponse:
        rows = await self._p.list_invitations_sorted(status_filter)
        return AdminInvitationListResponse(invitations=[_invitation_to_row(r) for r in rows])

    async def create_invitation(
        self,
        *,
        body: CreateInvitationBody,
        session_user_id: str,
    ) -> CreateInvitationResponse:
        roles = body.roles
        email_norm = str(body.email).strip().lower()
        tenant_id = await self._actor_tenant_id(session_user_id)

        if await self._p.count_platform_users_with_email_in_tenant(tenant_id, email_norm) > 0:
            raise AdminUserManagementDomainError(
                "A user with this email already exists.",
                reason_code=EMAIL_USER_EXISTS,
            )

        if await self._p.count_pending_invitations_for_email_in_tenant(tenant_id, email_norm) > 0:
            raise AdminUserManagementDomainError(
                "A pending invitation already exists for this email.",
                reason_code=EMAIL_PENDING_INVITATION,
            )

        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        inv_id = str(uuid.uuid4())
        now = _now_naive_utc()
        expires = now + timedelta(days=body.expires_in_days)
        display_name = body.name.strip()

        await self._p.insert_pending_invitation(
            NewInvitationPayload(
                id=inv_id,
                tenant_id=tenant_id,
                email=email_norm,
                invitee_name=display_name,
                primary_role=roles[0],
                roles=roles,
                invited_by=session_user_id,
                token_hash=token_hash,
                created_at=now,
                expires_at=expires,
                metadata_json=None,
            ),
        )
        await self._p.enqueue_invitation_email(
            recipient_email=email_norm,
            raw_token=token,
            expires_at=expires,
            invitation_roles=list(roles),
        )

        return CreateInvitationResponse(
            id=inv_id,
            email=email_norm,
            roles=roles,
            expires_at=expires.isoformat(),
            message=(
                "Invitation created. An acceptance link email has been queued "
                "(ensure the worker is running and email is configured)."
            ),
        )

    async def update_invitation_roles(
        self,
        *,
        invitation_id: str,
        roles_raw: list[str],
    ) -> AdminInvitationRow:
        roles = _normalize_roles(roles_raw)
        rec = await self._p.get_invitation_record(invitation_id)
        if rec is None:
            raise AdminUserManagementDomainError(
                "Invitation not found.",
                reason_code=INVITATION_NOT_FOUND,
            )
        if rec.status != "pending":
            raise AdminUserManagementDomainError(
                "Only pending invitations can be edited.",
                reason_code=INVITATION_NOT_PENDING_EDIT,
            )

        updated = await self._p.update_pending_invitation_roles_and_commit(invitation_id, roles)
        if updated is None:
            raise AdminUserManagementDomainError(
                "Invitation not found.",
                reason_code=INVITATION_NOT_FOUND,
            )
        return _invitation_to_row(updated)

    async def resend_invitation(self, *, invitation_id: str) -> AdminInvitationRow:
        rec = await self._p.get_invitation_record(invitation_id)
        if rec is None:
            raise AdminUserManagementDomainError(
                "Invitation not found.",
                reason_code=INVITATION_NOT_FOUND,
            )
        if rec.status != "pending":
            raise AdminUserManagementDomainError(
                "Only pending invitations can be resent.",
                reason_code=INVITATION_NOT_PENDING_RESEND,
            )

        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now = _now_naive_utc()
        new_expires = now + timedelta(days=7)

        updated = await self._p.resend_invitation_apply_token_enqueue(
            invitation_id,
            token_hash=token_hash,
            expires_at=new_expires,
            raw_token=token,
        )
        if updated is None:
            raise AdminUserManagementDomainError(
                "Invitation not found.",
                reason_code=INVITATION_NOT_FOUND,
            )
        return _invitation_to_row(updated)

    async def cancel_invitation(self, *, invitation_id: str, session_user_id: str) -> AdminInvitationRow:
        rec = await self._p.get_invitation_record(invitation_id)
        if rec is None:
            raise AdminUserManagementDomainError(
                "Invitation not found.",
                reason_code=INVITATION_NOT_FOUND,
            )
        if rec.status != "pending":
            raise AdminUserManagementDomainError(
                "Only pending invitations can be cancelled.",
                reason_code=INVITATION_NOT_PENDING_CANCEL,
            )

        updated = await self._p.cancel_pending_invitation_and_commit(invitation_id, session_user_id)
        if updated is None:
            raise AdminUserManagementDomainError(
                "Invitation not found.",
                reason_code=INVITATION_NOT_FOUND,
            )
        return _invitation_to_row(updated)
