"""Persistence helpers for auth flows using SQLAlchemy Core (shared API metadata)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from domain.entities.auth import (
    AuthSession,
    MagicLink,
    SessionId,
    SessionStatus,
    TenantOperatorBrowserSession,
    UserRole,
)
from domain.value_objects.identifiers import PlatformUserId
from eventing import domain_event_to_envelope
from eventing.types import EventEnvelope
from sqlalchemy import delete, desc, func, insert, select, update
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import cast as sa_cast

from infrastructure.adapters.database.auth_tables import (
    auth_sessions_table,
    event_outbox_table,
    magic_links_table,
)
from infrastructure.database.models import PlatformUser as PlatformUserRow


def _as_naive_utc(dt: datetime | None) -> datetime | None:
    """Normalize DB ``timestamptz`` to naive UTC for domain code using ``datetime.utcnow()``."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(UTC).replace(tzinfo=None)


def _as_platform_user_id(raw: object | None) -> PlatformUserId | None:
    if raw is None:
        return None
    return PlatformUserId(value=str(raw))


class AuthMagicLinkSqlRepository:
    """MagicLinkRepository backed by the ``magic_links`` table."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, magic_link: MagicLink) -> None:
        exists = await self._session.execute(
            select(magic_links_table.c.token_hash).where(
                magic_links_table.c.token_hash == magic_link.token_hash
            )
        )
        row = exists.first()
        values = {
            "email": magic_link.email,
            "user_id": str(magic_link.user_id.value) if magic_link.user_id else None,
            "created_at": magic_link.created_at,
            "expires_at": magic_link.expires_at,
            "used": magic_link.used,
            "used_at": magic_link.used_at,
            "request_origin": magic_link.request_origin,
            "request_device_fingerprint": magic_link.request_device_fingerprint,
        }
        if row:
            await self._session.execute(
                update(magic_links_table)
                .where(magic_links_table.c.token_hash == magic_link.token_hash)
                .values(**values)
            )
        else:
            await self._session.execute(
                insert(magic_links_table).values(token_hash=magic_link.token_hash, **values)
            )
        await self._session.flush()

    async def find_by_token_hash(self, token_hash: str) -> MagicLink | None:
        stmt = select(magic_links_table).where(magic_links_table.c.token_hash == token_hash)
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        if not row:
            return None
        user_id = _as_platform_user_id(row["user_id"]) if row["user_id"] else None
        ro = row.get("request_origin")
        raw_fp = row.get("request_device_fingerprint")
        request_fp: dict[str, Any] | None = None
        if isinstance(raw_fp, dict):
            request_fp = raw_fp
        return MagicLink(
            token_hash=row["token_hash"],
            email=row["email"],
            user_id=user_id,
            created_at=_as_naive_utc(row["created_at"]),
            expires_at=_as_naive_utc(row["expires_at"]),
            used=row["used"],
            used_at=_as_naive_utc(row["used_at"]),
            request_origin=str(ro).strip() if ro else None,
            request_device_fingerprint=request_fp,
        )

    async def delete_expired(self, before: datetime) -> int:
        stmt = delete(magic_links_table).where(magic_links_table.c.expires_at < before)
        result = await self._session.execute(stmt)
        await self._session.flush()
        return int(result.rowcount or 0)

    async def delete_by_email(self, email: str) -> int:
        stmt = delete(magic_links_table).where(magic_links_table.c.email == email)
        result = await self._session.execute(stmt)
        await self._session.flush()
        return int(result.rowcount or 0)


class AuthSessionSqlRepository:
    """SessionRepository backed by the ``auth_sessions`` table (v1 migration shape)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, session: AuthSession) -> None:
        stmt = select(auth_sessions_table).where(auth_sessions_table.c.id == session.id.value)
        result = await self._session.execute(stmt)
        existing = result.first()
        values = {
            "id": session.id.value,
            "user_id": str(session.user_id.value),
            "role": session.role.value,
            "status": session.status.value,
            "created_at": session.created_at,
            "expires_at": session.expires_at,
            "revoked_at": session.revoked_at,
            "last_activity": session.last_activity,
        }
        if existing:
            await self._session.execute(
                update(auth_sessions_table)
                .where(auth_sessions_table.c.id == session.id.value)
                .values(**values)
            )
        else:
            await self._session.execute(insert(auth_sessions_table).values(**values))
        await self._session.flush()

    async def find_by_id(self, session_id: SessionId) -> AuthSession | None:
        stmt = select(auth_sessions_table).where(auth_sessions_table.c.id == session_id.value)
        result = await self._session.execute(stmt)
        row = result.mappings().first()
        if not row:
            return None
        return AuthSession(
            id=SessionId(value=str(row["id"])),
            user_id=PlatformUserId(value=str(row["user_id"])),
            role=UserRole(row["role"]),
            status=SessionStatus(row["status"]),
            created_at=_as_naive_utc(row["created_at"]),
            expires_at=_as_naive_utc(row["expires_at"]),
            revoked_at=_as_naive_utc(row["revoked_at"]),
            last_activity=_as_naive_utc(row["last_activity"]),
        )

    async def find_by_refresh_token_hash(self, refresh_token_hash: str) -> AuthSession | None:
        _ = refresh_token_hash
        return None

    async def find_active_by_user(self, user_id: PlatformUserId) -> list[AuthSession]:
        stmt = (
            select(auth_sessions_table)
            .where(auth_sessions_table.c.user_id == str(user_id.value))
            .where(auth_sessions_table.c.status == SessionStatus.ACTIVE.value)
        )
        result = await self._session.execute(stmt)
        rows = result.mappings().all()
        return [
            AuthSession(
                id=SessionId(value=str(r["id"])),
                user_id=PlatformUserId(value=str(r["user_id"])),
                role=UserRole(r["role"]),
                status=SessionStatus(r["status"]),
                created_at=_as_naive_utc(r["created_at"]),
                expires_at=_as_naive_utc(r["expires_at"]),
                revoked_at=_as_naive_utc(r["revoked_at"]),
                last_activity=_as_naive_utc(r["last_activity"]),
            )
            for r in rows
        ]

    async def revoke_all_for_user(self, user_id: PlatformUserId, revoked_at: datetime) -> int:
        stmt = (
            update(auth_sessions_table)
            .where(auth_sessions_table.c.user_id == str(user_id.value))
            .where(auth_sessions_table.c.status == SessionStatus.ACTIVE.value)
            .values(status=SessionStatus.REVOKED.value, revoked_at=revoked_at)
        )
        result = await self._session.execute(stmt)
        await self._session.flush()
        return int(result.rowcount or 0)

    async def delete_expired(self, before: datetime) -> int:
        stmt = delete(auth_sessions_table).where(auth_sessions_table.c.expires_at < before)
        result = await self._session.execute(stmt)
        await self._session.flush()
        return int(result.rowcount or 0)

    async def delete_by_id(self, session_id: SessionId) -> bool:
        stmt = delete(auth_sessions_table).where(auth_sessions_table.c.id == session_id.value)
        result = await self._session.execute(stmt)
        await self._session.flush()
        return int(result.rowcount or 0) > 0

    async def mark_suspicious(self, session_id: SessionId, current_time: datetime) -> bool:
        _ = session_id, current_time
        return False

    async def list_active_operator_sessions_for_tenant(
        self,
        tenant_id: uuid.UUID,
    ) -> list[TenantOperatorBrowserSession]:
        user_uuid = sa_cast(auth_sessions_table.c.user_id, PG_UUID(as_uuid=True))
        stmt = (
            select(
                auth_sessions_table.c.id,
                auth_sessions_table.c.user_id,
                PlatformUserRow.email,
                PlatformUserRow.name,
                auth_sessions_table.c.created_at,
                auth_sessions_table.c.expires_at,
                auth_sessions_table.c.last_activity,
            )
            .select_from(
                auth_sessions_table.join(PlatformUserRow, PlatformUserRow.id == user_uuid),
            )
            .where(
                PlatformUserRow.tenant_id == tenant_id,
                auth_sessions_table.c.status == SessionStatus.ACTIVE.value,
                auth_sessions_table.c.revoked_at.is_(None),
                auth_sessions_table.c.expires_at > func.now(),
            )
            .order_by(desc(auth_sessions_table.c.created_at))
        )
        result = await self._session.execute(stmt)
        rows = result.mappings().all()
        out: list[TenantOperatorBrowserSession] = []
        for r in rows:
            created = _as_naive_utc(r["created_at"])
            expires = _as_naive_utc(r["expires_at"])
            last_act = _as_naive_utc(r["last_activity"])
            if created is None or expires is None:
                continue
            out.append(
                TenantOperatorBrowserSession(
                    session_id=str(r["id"]),
                    member_id=str(r["user_id"]),
                    member_email=str(r["email"]),
                    member_display_name=str(r["name"]),
                    created_at=created,
                    expires_at=expires,
                    last_activity_at=last_act,
                )
            )
        return out


class AuthOutboxSqlRepository:
    """Minimal outbox writer for auth domain events."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, event: Any) -> None:
        envelope = event if isinstance(event, EventEnvelope) else domain_event_to_envelope(event)
        meta_payload = {
            "correlation_id": envelope.metadata.correlation_id,
            "causation_id": envelope.metadata.causation_id,
            "timestamp": envelope.metadata.timestamp.isoformat(),
            "user_id": envelope.metadata.user_id,
            "source": envelope.metadata.source,
        }
        await self._session.execute(
            insert(event_outbox_table).values(
                event_id=envelope.event_id,
                event_type=envelope.event_type,
                aggregate_type=envelope.payload.get("aggregate_type"),
                aggregate_id=envelope.aggregate_id,
                payload=envelope.payload,
                metadata=meta_payload,
                correlation_id=envelope.metadata.correlation_id,
                causation_id=envelope.metadata.causation_id,
                status="pending",
                retry_count=0,
                next_retry_at=None,
                created_at=datetime.utcnow(),
                dispatched_at=None,
                failed_at=None,
                last_error=None,
                published=False,
                published_at=None,
                failed=False,
            )
        )
        await self._session.flush()
