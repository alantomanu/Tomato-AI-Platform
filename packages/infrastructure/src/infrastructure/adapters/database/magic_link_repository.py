"""Magic link token repository for database operations."""

from __future__ import annotations

import secrets
import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.datetime_compat import utc_now
from infrastructure.database.models import MagicLinkToken


class MagicLinkTokenRepository:
    """Repository for magic link token database operations."""

    def __init__(self, db: AsyncSession):
        """Initialize repository.

        Args:
            db: Database session
        """
        self.db = db

    async def create(
        self,
        platform_user_id: uuid.UUID,
        email: str,
        expires_in_minutes: int = 15,
        ip_address: str | None = None,
    ) -> MagicLinkToken:
        """Create new magic link token.

        Args:
            platform_user_id: PlatformUser UUID
            email: PlatformUser email address
            expires_in_minutes: Token expiration time in minutes
            ip_address: Client IP address

        Returns:
            Created magic link token
        """
        token = secrets.token_urlsafe(32)
        now = utc_now()

        magic_link = MagicLinkToken(
            id=uuid.uuid4(),
            platform_user_id=platform_user_id,
            token=token,
            email=email,
            created_at=now,
            expires_at=now + timedelta(minutes=expires_in_minutes),
            ip_address=ip_address,
        )

        self.db.add(magic_link)
        await self.db.flush()
        return magic_link

    async def get_by_token(self, token: str) -> MagicLinkToken | None:
        """Get magic link token by token value.

        Args:
            token: Magic link token

        Returns:
            Magic link token entity if found, None otherwise
        """
        result = await self.db.execute(
            select(MagicLinkToken).where(MagicLinkToken.token == token)
        )
        return result.scalar_one_or_none()

    async def mark_as_used(self, token_id: uuid.UUID) -> MagicLinkToken | None:
        """Mark magic link token as used.

        Args:
            token_id: Magic link token UUID

        Returns:
            Updated magic link token if found, None otherwise
        """
        result = await self.db.execute(
            select(MagicLinkToken).where(MagicLinkToken.id == token_id)
        )
        magic_link = result.scalar_one_or_none()

        if magic_link:
            magic_link.used_at = utc_now()

        return magic_link

    async def get_valid_token(self, token: str) -> MagicLinkToken | None:
        """Get valid (unused and not expired) magic link token.

        Args:
            token: Magic link token

        Returns:
            Valid magic link token if found, None otherwise
        """
        result = await self.db.execute(
            select(MagicLinkToken)
            .where(MagicLinkToken.token == token)
            .where(MagicLinkToken.used_at.is_(None))
            .where(MagicLinkToken.expires_at > func.now())
        )
        return result.scalar_one_or_none()

    async def delete_expired_tokens(self) -> int:
        """Delete all expired magic link tokens.

        Returns:
            Number of tokens deleted
        """
        from sqlalchemy import delete

        result = await self.db.execute(
            delete(MagicLinkToken).where(MagicLinkToken.expires_at < func.now())
        )

        return result.rowcount or 0

    async def get_unused_tokens_by_email(
        self, email: str, limit: int = 10
    ) -> list[MagicLinkToken]:
        """Get unused magic link tokens for an email.

        Args:
            email: PlatformUser email address
            limit: Maximum number of results

        Returns:
            List of unused magic link tokens
        """
        result = await self.db.execute(
            select(MagicLinkToken)
            .where(MagicLinkToken.email == email)
            .where(MagicLinkToken.used_at.is_(None))
            .limit(limit)
        )
        return list(result.scalars().all())
