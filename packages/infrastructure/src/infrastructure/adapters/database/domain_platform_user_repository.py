"""Maps ``platform_users`` rows to domain ``PlatformUser`` for application-layer auth use cases."""

from __future__ import annotations

import uuid
from datetime import datetime

from domain.entities.platform_user import PlatformUser, PlatformUserStatus
from domain.repositories.platform_user_repository import PlatformUserRepository
from domain.value_objects.identifiers import PlatformUserId
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.models import PlatformUser as PlatformUserRow
from infrastructure.database.platform_roles import (
    ensure_user_has_member_role,
    fetch_role_keys_for_user,
)
from infrastructure.database.tenant_ids import DEFAULT_TENANT_ID


def _to_domain(row: PlatformUserRow) -> PlatformUser:
    status_raw = (row.status or "active").lower()
    try:
        status = PlatformUserStatus(status_raw)
    except ValueError:
        status = PlatformUserStatus.ACTIVE
    created = row.created_at.replace(tzinfo=None) if row.created_at.tzinfo else row.created_at
    return PlatformUser(
        id=PlatformUserId(str(row.id)),
        name=row.name,
        email=row.email,
        status=status,
        created_at=created,
    )


class SqlDomainPlatformUserRepository(PlatformUserRepository):
    """PlatformUserRepository protocol implementation backed by the API ORM model."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_id(self, platform_user_id: PlatformUserId) -> PlatformUser | None:
        try:
            uid = uuid.UUID(platform_user_id.value)
        except ValueError:
            return None
        result = await self._session.execute(select(PlatformUserRow).where(PlatformUserRow.id == uid))
        row = result.scalar_one_or_none()
        return _to_domain(row) if row else None

    async def find_tenant_id_for_member(self, platform_user_id: PlatformUserId) -> uuid.UUID | None:
        try:
            uid = uuid.UUID(platform_user_id.value)
        except ValueError:
            return None
        row = await self._session.get(PlatformUserRow, uid)
        return row.tenant_id if row else None

    async def assigned_roles_for(self, platform_user_id: PlatformUserId) -> list[str]:
        try:
            uid = uuid.UUID(platform_user_id.value)
        except ValueError:
            return []
        return await fetch_role_keys_for_user(self._session, uid)

    async def update_last_login(self, platform_user_id: PlatformUserId) -> None:
        try:
            uid = uuid.UUID(platform_user_id.value)
        except ValueError:
            return
        row = await self._session.get(PlatformUserRow, uid)
        if row is None:
            return
        now = datetime.utcnow()
        row.last_login_at = now
        row.updated_at = now

    async def find_by_email(self, email: str) -> PlatformUser | None:
        normalized = email.strip().lower()
        result = await self._session.execute(
            select(PlatformUserRow).where(
                PlatformUserRow.email == normalized,
                PlatformUserRow.tenant_id == DEFAULT_TENANT_ID,
            )
        )
        row = result.scalar_one_or_none()
        return _to_domain(row) if row else None

    async def find_or_create_by_email(self, email: str) -> PlatformUser:
        normalized = email.strip().lower()
        existing = await self.find_by_email(normalized)
        if existing:
            return existing

        local = normalized.split("@")[0].replace(".", " ").replace("_", " ").strip()
        display_name = local.title() if local else "PlatformUser member"

        row = PlatformUserRow(
            id=uuid.uuid4(),
            tenant_id=DEFAULT_TENANT_ID,
            email=normalized,
            name=display_name,
            status=PlatformUserStatus.ACTIVE.value,
        )
        self._session.add(row)
        await self._session.flush()
        await ensure_user_has_member_role(self._session, row.id)
        return _to_domain(row)

    async def save(self, platform_user: PlatformUser) -> None:
        raise NotImplementedError("PlatformUser persistence is not wired through this adapter.")

    async def delete(self, platform_user_id: PlatformUserId) -> None:
        raise NotImplementedError("PlatformUser deletion is not wired through this adapter.")

    async def list_all(self, limit: int = 100, offset: int = 0) -> list[PlatformUser]:
        result = await self._session.execute(select(PlatformUserRow).limit(limit).offset(offset))
        rows = result.scalars().all()
        return [_to_domain(r) for r in rows]
