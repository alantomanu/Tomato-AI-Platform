"""Persistence helpers for normalized platform roles (users ↔ platform_roles)."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.models import PlatformRole, UserPlatformRole


async def fetch_role_keys_for_users(
    session: AsyncSession,
    user_ids: list[uuid.UUID],
) -> dict[uuid.UUID, list[str]]:
    if not user_ids:
        return {}
    stmt = (
        select(UserPlatformRole.user_id, PlatformRole.role_key)
        .join(PlatformRole, PlatformRole.id == UserPlatformRole.platform_role_id)
        .where(UserPlatformRole.user_id.in_(user_ids))
        .order_by(UserPlatformRole.user_id, PlatformRole.role_key)
    )
    out: dict[uuid.UUID, list[str]] = {}
    result = await session.execute(stmt)
    for uid, role_key in result:
        out.setdefault(uid, []).append(role_key)
    return out


async def fetch_role_keys_for_user(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    stmt = (
        select(PlatformRole.role_key)
        .join(UserPlatformRole, UserPlatformRole.platform_role_id == PlatformRole.id)
        .where(UserPlatformRole.user_id == user_id)
        .order_by(PlatformRole.role_key)
    )
    return list((await session.scalars(stmt)).all())


async def replace_user_platform_roles(
    session: AsyncSession,
    user_id: uuid.UUID,
    role_keys: list[str],
) -> None:
    """Replace all platform roles for a user with the given role keys (validated)."""
    normalized = sorted({str(r).strip().lower() for r in role_keys if r})
    if not normalized:
        normalized = ["member"]

    stmt = select(PlatformRole).where(PlatformRole.role_key.in_(normalized))
    rows = list((await session.scalars(stmt)).all())
    if len(rows) != len(normalized):
        found = {r.role_key for r in rows}
        missing = set(normalized) - found
        raise ValueError(f"Unknown platform role key(s): {sorted(missing)}")

    await session.execute(delete(UserPlatformRole).where(UserPlatformRole.user_id == user_id))
    for pr in rows:
        session.add(UserPlatformRole(user_id=user_id, platform_role_id=pr.id))
    await session.flush()


async def ensure_user_has_member_role(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Ensure at least the ``member`` role exists (for newly created accounts)."""
    keys = await fetch_role_keys_for_user(session, user_id)
    if keys:
        return
    stmt = select(PlatformRole.id).where(PlatformRole.role_key == "member")
    fid = await session.scalar(stmt)
    if fid is None:
        raise RuntimeError("platform_roles seed missing 'member'")
    session.add(UserPlatformRole(user_id=user_id, platform_role_id=fid))
    await session.flush()
