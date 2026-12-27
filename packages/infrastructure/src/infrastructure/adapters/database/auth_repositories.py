"""SQLAlchemy repository implementations for authentication (magic links)."""

from __future__ import annotations

from datetime import datetime

from domain.entities.auth import MagicLink
from domain.value_objects.identifiers import PlatformUserId
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.legacy_auth_models import MagicLinkModel


class SQLAlchemyMagicLinkRepository:
    """SQLAlchemy implementation of MagicLinkRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, magic_link: MagicLink) -> None:
        """Save or update a magic link."""
        model = MagicLinkModel(
            token_hash=magic_link.token_hash,
            email=magic_link.email,
            user_id=str(magic_link.user_id.value) if magic_link.user_id else None,
            created_at=magic_link.created_at,
            expires_at=magic_link.expires_at,
            used=magic_link.used,
            used_at=magic_link.used_at,
        )

        await self._session.merge(model)
        await self._session.commit()

    async def find_by_token_hash(self, token_hash: str) -> MagicLink | None:
        """Find a magic link by its token hash."""
        stmt = select(MagicLinkModel).where(MagicLinkModel.token_hash == token_hash)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()

        if not model:
            return None

        user_id = PlatformUserId(value=model.user_id) if model.user_id else None

        return MagicLink(
            token_hash=model.token_hash,
            email=model.email,
            user_id=user_id,
            created_at=model.created_at,
            expires_at=model.expires_at,
            used=model.used,
            used_at=model.used_at,
        )

    async def delete_expired(self, before: datetime) -> int:
        """Delete expired magic links."""
        stmt = delete(MagicLinkModel).where(MagicLinkModel.expires_at < before)
        result = await self._session.execute(stmt)
        await self._session.commit()
        return result.rowcount or 0

    async def delete_by_email(self, email: str) -> int:
        """Delete all magic links for an email address."""
        stmt = delete(MagicLinkModel).where(MagicLinkModel.email == email)
        result = await self._session.execute(stmt)
        await self._session.commit()
        return result.rowcount or 0
