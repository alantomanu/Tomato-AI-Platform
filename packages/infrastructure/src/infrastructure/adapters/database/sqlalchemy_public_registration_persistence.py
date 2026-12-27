"""SQLAlchemy persistence for public invitation registration."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from application.ports.public_registration_persistence import PublicRegistrationPersistencePort
from application.public_registration.persistence_records import (
    AcceptPersistenceOutcome,
    InvitationPublicRecord,
    PlatformUserPublicRecord,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.adapters.database.platform_user_repository import PlatformUserRepository
from infrastructure.database.models import DbInvitation, PlatformUser
from infrastructure.database.platform_roles import replace_user_platform_roles


def _now_naive_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _invitation_record(inv: DbInvitation) -> InvitationPublicRecord:
    meta = inv.metadata_
    meta_dict = meta if isinstance(meta, dict) else None
    return InvitationPublicRecord(
        id=inv.id,
        tenant_id=inv.tenant_id,
        email=inv.email,
        status=inv.status,
        expires_at=inv.expires_at,
        metadata=meta_dict,
        roles_json=inv.roles,
        role_single=inv.role,
    )


def _platform_user_record(f: PlatformUser) -> PlatformUserPublicRecord:
    return PlatformUserPublicRecord(
        id=f.id,
        tenant_id=f.tenant_id,
        name=f.name,
        email=f.email,
    )


class SqlAlchemyPublicRegistrationPersistence(PublicRegistrationPersistencePort):
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def find_invitation_by_token_hash(self, token_hash: str) -> InvitationPublicRecord | None:
        inv = await self._db.scalar(select(DbInvitation).where(DbInvitation.token_hash == token_hash))
        return _invitation_record(inv) if inv else None

    async def find_platform_user_by_email_in_tenant(
        self, *, tenant_id: uuid.UUID, email: str
    ) -> PlatformUserPublicRecord | None:
        f = await self._db.scalar(
            select(PlatformUser).where(
                PlatformUser.tenant_id == tenant_id,
                func.lower(PlatformUser.email) == email.lower(),
            ),
        )
        return _platform_user_record(f) if f else None

    async def complete_accept_reregistration(
        self,
        *,
        token_hash: str,
        platform_user_id: uuid.UUID,
        new_name: str,
        role_keys: list[str],
        accepted_at: datetime,
    ) -> AcceptPersistenceOutcome:
        inv = await self._db.scalar(select(DbInvitation).where(DbInvitation.token_hash == token_hash))
        if inv is None:
            raise RuntimeError("invitation missing during accept transaction")
        existing = await self._db.get(PlatformUser, platform_user_id)
        if existing is None:
            raise RuntimeError("platform_user missing during accept transaction")

        existing.name = new_name
        await replace_user_platform_roles(self._db, existing.id, role_keys)
        inv.status = "accepted"
        inv.accepted_at = accepted_at
        inv.accepted_by_user_id = str(existing.id)
        uid = existing.id
        await self._db.commit()
        primary = role_keys[0] if role_keys else "member"
        return AcceptPersistenceOutcome(
            user_id=uid,
            email=inv.email,
            primary_role=primary,
        )

    async def complete_accept_new_invitee(
        self,
        *,
        token_hash: str,
        email: str,
        invitee_name: str,
        role_keys: list[str],
        accepted_at: datetime,
    ) -> AcceptPersistenceOutcome:
        inv = await self._db.scalar(select(DbInvitation).where(DbInvitation.token_hash == token_hash))
        if inv is None:
            raise RuntimeError("invitation missing during accept transaction")

        repo = PlatformUserRepository(self._db)
        platform_user = await repo.create(
            email=email,
            name=invitee_name,
            status="active",
            tenant_id=inv.tenant_id,
        )
        await replace_user_platform_roles(self._db, platform_user.id, role_keys)

        inv.status = "accepted"
        inv.accepted_at = accepted_at
        inv.accepted_by_user_id = str(platform_user.id)
        uid = platform_user.id
        await self._db.commit()
        primary = role_keys[0] if role_keys else "member"
        return AcceptPersistenceOutcome(
            user_id=uid,
            email=email,
            primary_role=primary,
        )
