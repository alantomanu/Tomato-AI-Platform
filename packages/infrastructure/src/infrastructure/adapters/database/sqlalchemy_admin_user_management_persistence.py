"""SQLAlchemy persistence for admin user / invitation management (CRUD + outbox only)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from application.admin_user_management.persistence_records import (
    InvitationAdminRecord,
    NewInvitationPayload,
    PlatformUserAdminRecord,
)
from application.ports.admin_user_management_persistence import (
    AdminUserManagementPersistencePort,
    InvitationAuthProtocol,
)
from domain.platform_roles import ALLOWED_PLATFORM_ROLE_KEYS
from sqlalchemy import delete, exists, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.adapters.invitation.invitation_email_outbox import enqueue_invitation_email_job
from infrastructure.database.models import (
    DbInvitation,
    PlatformRole,
    PlatformUser,
    UserPlatformRole,
)
from infrastructure.database.platform_roles import (
    fetch_role_keys_for_user,
    fetch_role_keys_for_users,
    replace_user_platform_roles,
)


def _user_has_platform_role(role_key: str):
    return exists(
        select(1)
        .select_from(UserPlatformRole)
        .join(PlatformRole, PlatformRole.id == UserPlatformRole.platform_role_id)
        .where(
            UserPlatformRole.user_id == PlatformUser.id,
            PlatformRole.role_key == role_key,
        )
    )


def _now_naive_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _platform_user_row(f: PlatformUser) -> PlatformUserAdminRecord:
    return PlatformUserAdminRecord(
        id=f.id,
        tenant_id=f.tenant_id,
        name=f.name,
        email=f.email,
        status=f.status,
        created_at=f.created_at,
        last_login_at=f.last_login_at,
        assessment_demo_user=bool(f.assessment_demo_user),
    )


def _invitation_record(inv: DbInvitation) -> InvitationAdminRecord:
    return InvitationAdminRecord(
        id=inv.id,
        email=inv.email,
        invitee_name=inv.invitee_name,
        roles_value=inv.roles,
        status=inv.status,
        created_at=inv.created_at,
        expires_at=inv.expires_at,
    )


class SqlAlchemyAdminUserManagementPersistence(AdminUserManagementPersistencePort):
    def __init__(self, db: AsyncSession, auth: InvitationAuthProtocol) -> None:
        self._db = db
        self._auth = auth

    async def summary_counts(self) -> tuple[int, int, int]:
        total_users = int(await self._db.scalar(select(func.count()).select_from(PlatformUser)) or 0)
        admin_capable = or_(
            _user_has_platform_role("admin"),
            _user_has_platform_role("super_admin"),
        )
        users_with_admin = int(
            await self._db.scalar(select(func.count()).select_from(PlatformUser).where(admin_capable)) or 0,
        )
        pending_inv = int(
            await self._db.scalar(
                select(func.count())
                .select_from(DbInvitation)
                .where(DbInvitation.status == "pending"),
            )
            or 0,
        )
        return total_users, users_with_admin, pending_inv

    async def list_platform_users_for_admin(
        self,
        *,
        search: str | None,
        role_filter_lowercase: str | None,
    ) -> list[PlatformUserAdminRecord]:
        stmt = select(PlatformUser).order_by(PlatformUser.name.asc())
        if search and search.strip():
            q = f"%{search.strip()}%"
            stmt = stmt.where(or_(PlatformUser.name.ilike(q), PlatformUser.email.ilike(q)))
        if role_filter_lowercase is not None and role_filter_lowercase in ALLOWED_PLATFORM_ROLE_KEYS:
            rlow = role_filter_lowercase
            if rlow == "super_admin":
                stmt = stmt.where(_user_has_platform_role("super_admin"))
            elif rlow == "admin":
                stmt = stmt.where(
                    or_(
                        _user_has_platform_role("admin"),
                        _user_has_platform_role("super_admin"),
                    )
                )
            else:
                stmt = stmt.where(_user_has_platform_role(rlow))

        rows = (await self._db.scalars(stmt)).all()
        return [_platform_user_row(f) for f in rows]

    async def role_keys_by_user_ids(self, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
        return await fetch_role_keys_for_users(self._db, user_ids)

    async def get_platform_user(self, user_id: uuid.UUID) -> PlatformUserAdminRecord | None:
        row = await self._db.get(PlatformUser, user_id)
        return _platform_user_row(row) if row else None

    async def set_assessment_demo_user(self, user_id: uuid.UUID, value: bool) -> None:
        row = await self._db.get(PlatformUser, user_id)
        if row is None:
            return
        row.assessment_demo_user = value
        await self._db.commit()

    async def role_keys_for_user(self, user_id: uuid.UUID) -> list[str]:
        return await fetch_role_keys_for_user(self._db, user_id)

    async def replace_platform_roles_and_commit(self, user_id: uuid.UUID, role_keys: list[str]) -> None:
        await replace_user_platform_roles(self._db, user_id, role_keys)
        await self._db.commit()

    async def count_super_admin_role_assignments_globally(self) -> int:
        return int(
            await self._db.scalar(
                select(func.count())
                .select_from(UserPlatformRole)
                .join(PlatformRole, PlatformRole.id == UserPlatformRole.platform_role_id)
                .where(PlatformRole.role_key == "super_admin"),
            )
            or 0,
        )

    async def delete_sessions_and_platform_user_commit(self, user_id: uuid.UUID) -> None:
        await self._db.execute(
            text("DELETE FROM auth_sessions WHERE CAST(user_id AS text) = CAST(:uid AS text)"),
            {"uid": str(user_id)},
        )
        await self._db.execute(delete(PlatformUser).where(PlatformUser.id == user_id))
        await self._db.commit()

    async def revoke_pending_invitations_for_email(
        self,
        *,
        tenant_id: uuid.UUID,
        email_norm: str,
        revoked_by: str,
        reason: str,
    ) -> None:
        now = _now_naive_utc()
        stmt = select(DbInvitation).where(
            DbInvitation.tenant_id == tenant_id,
            DbInvitation.email == email_norm,
            DbInvitation.status == "pending",
        )
        for inv in (await self._db.scalars(stmt)).all():
            inv.status = "revoked"
            inv.revoked_at = now
            inv.revoked_by = revoked_by
            inv.revocation_reason = reason

    async def insert_pending_invitation(self, payload: NewInvitationPayload) -> None:
        row = DbInvitation(
            id=payload.id,
            tenant_id=payload.tenant_id,
            email=payload.email,
            invitee_name=payload.invitee_name,
            role=payload.primary_role,
            roles=payload.roles,
            invited_by=payload.invited_by,
            token_hash=payload.token_hash,
            status="pending",
            created_at=payload.created_at,
            expires_at=payload.expires_at,
            metadata_=payload.metadata_json,
        )
        self._db.add(row)
        await self._db.flush()

    async def enqueue_invitation_email(
        self,
        *,
        recipient_email: str,
        raw_token: str,
        expires_at: datetime,
        invitation_roles: list[str],
    ) -> None:
        await enqueue_invitation_email_job(
            self._db,
            self._auth,
            recipient_email=recipient_email,
            raw_token=raw_token,
            expires_at=expires_at,
            invitation_roles=list(invitation_roles),
        )

    async def count_platform_users_with_email_in_tenant(self, tenant_id: uuid.UUID, email_norm: str) -> int:
        n = await self._db.scalar(
            select(func.count())
            .select_from(PlatformUser)
            .where(PlatformUser.tenant_id == tenant_id, PlatformUser.email == email_norm),
        )
        return int(n or 0)

    async def count_pending_invitations_for_email_in_tenant(
        self, tenant_id: uuid.UUID, email_norm: str
    ) -> int:
        n = await self._db.scalar(
            select(func.count())
            .select_from(DbInvitation)
            .where(
                DbInvitation.tenant_id == tenant_id,
                DbInvitation.email == email_norm,
                DbInvitation.status == "pending",
            ),
        )
        return int(n or 0)

    async def list_invitations_sorted(self, status_filter: str) -> list[InvitationAdminRecord]:
        stmt = (
            select(DbInvitation)
            .where(DbInvitation.status == status_filter)
            .order_by(DbInvitation.created_at.desc())
        )
        rows = (await self._db.scalars(stmt)).all()
        return [_invitation_record(inv) for inv in rows]

    async def get_invitation_record(self, invitation_id: str) -> InvitationAdminRecord | None:
        inv = await self._db.get(DbInvitation, invitation_id)
        return _invitation_record(inv) if inv else None

    async def update_pending_invitation_roles_and_commit(
        self,
        invitation_id: str,
        roles: list[str],
    ) -> InvitationAdminRecord | None:
        inv = await self._db.get(DbInvitation, invitation_id)
        if inv is None:
            return None
        inv.roles = roles
        inv.role = roles[0]
        await self._db.commit()
        await self._db.refresh(inv)
        return _invitation_record(inv)

    async def resend_invitation_apply_token_enqueue(
        self,
        invitation_id: str,
        *,
        token_hash: str,
        expires_at: datetime,
        raw_token: str,
    ) -> InvitationAdminRecord | None:
        inv = await self._db.get(DbInvitation, invitation_id)
        if inv is None:
            return None
        inv.token_hash = token_hash
        inv.expires_at = expires_at
        await self._db.flush()
        resend_roles = [str(x) for x in (inv.roles or []) if x is not None]
        if not resend_roles:
            resend_roles = [inv.role]
        await enqueue_invitation_email_job(
            self._db,
            self._auth,
            recipient_email=inv.email,
            raw_token=raw_token,
            expires_at=inv.expires_at,
            invitation_roles=resend_roles,
        )
        await self._db.refresh(inv)
        return _invitation_record(inv)

    async def cancel_pending_invitation_and_commit(
        self,
        invitation_id: str,
        session_user_id: str,
    ) -> InvitationAdminRecord | None:
        inv = await self._db.get(DbInvitation, invitation_id)
        if inv is None:
            return None
        now = _now_naive_utc()
        inv.status = "revoked"
        inv.revoked_at = now
        inv.revoked_by = session_user_id
        inv.revocation_reason = "Cancelled by administrator"
        await self._db.commit()
        await self._db.refresh(inv)
        return _invitation_record(inv)
