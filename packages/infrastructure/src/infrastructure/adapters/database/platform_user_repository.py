"""PlatformUser repository for database operations."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.models import PlatformUser
from infrastructure.database.platform_roles import ensure_user_has_member_role
from infrastructure.database.tenant_ids import DEFAULT_TENANT_ID


class PlatformUserRepository:
    """Repository for platform_user database operations.

    Implements data access layer following repository pattern.
    """

    def __init__(self, db: AsyncSession):
        """Initialize repository.

        Args:
            db: Database session
        """
        self.db = db

    async def create(
        self,
        email: str,
        name: str,
        status: str = "active",
        tenant_id: uuid.UUID | None = None,
    ) -> PlatformUser:
        """Create new platform_user member.

        Args:
            email: PlatformUser email address (unique)
            name: PlatformUser name
            status: PlatformUser status (default: active)
            tenant_id: Owning tenant (defaults to platform default tenant)

        Returns:
            Created platform_user entity

        Raises:
            ValueError: If email is empty or whitespace-only after normalization.
        """
        normalized_email = (email or "").strip()
        if not normalized_email:
            raise ValueError("Email is required")

        tid = tenant_id if tenant_id is not None else DEFAULT_TENANT_ID
        platform_user = PlatformUser(
            id=uuid.uuid4(),
            tenant_id=tid,
            email=normalized_email,
            name=name,
            status=status,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        self.db.add(platform_user)
        await self.db.flush()
        await ensure_user_has_member_role(self.db, platform_user.id)
        return platform_user

    async def get_by_id(self, platform_user_id: uuid.UUID) -> PlatformUser | None:
        """Get platform_user by ID.

        Args:
            platform_user_id: PlatformUser UUID

        Returns:
            PlatformUser entity if found, None otherwise
        """
        result = await self.db.execute(select(PlatformUser).where(PlatformUser.id == platform_user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> PlatformUser | None:
        """Get platform_user by email address.

        Args:
            email: PlatformUser email address

        Returns:
            PlatformUser entity if found, None otherwise
        """
        result = await self.db.execute(select(PlatformUser).where(PlatformUser.email == email))
        return result.scalar_one_or_none()

    async def find_or_create_by_email(
        self,
        email: str,
        name: str | None = None,
    ) -> PlatformUser:
        """Find platform_user by email or create if not exists.

        Args:
            email: PlatformUser email address
            name: PlatformUser name (used only if creating new)

        Returns:
            Existing or newly created platform_user entity
        """
        platform_user = await self.get_by_email(email)

        if platform_user:
            return platform_user

        # Extract name from email if not provided
        if not name:
            name = email.split("@")[0].replace(".", " ").title()

        return await self.create(email=email, name=name)

    async def update_last_login(self, platform_user_id: uuid.UUID) -> None:
        """Update platform_user's last login timestamp.

        Args:
            platform_user_id: PlatformUser UUID
        """
        platform_user = await self.get_by_id(platform_user_id)
        if platform_user:
            platform_user.last_login_at = datetime.utcnow()
            platform_user.updated_at = datetime.utcnow()

    async def update_status(self, platform_user_id: uuid.UUID, status: str) -> PlatformUser | None:
        """Update platform_user status.

        Args:
            platform_user_id: PlatformUser UUID
            status: New status

        Returns:
            Updated platform_user entity if found, None otherwise
        """
        platform_user = await self.get_by_id(platform_user_id)
        if platform_user:
            platform_user.status = status
            platform_user.updated_at = datetime.utcnow()
        return platform_user

    async def list_all(self, limit: int = 100, offset: int = 0) -> list[PlatformUser]:
        """List all platform_user members with pagination.

        Args:
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of platform_user entities
        """
        result = await self.db.execute(select(PlatformUser).limit(limit).offset(offset))
        return list(result.scalars().all())

    async def list_by_status(
        self, status: str, limit: int = 100, offset: int = 0
    ) -> list[PlatformUser]:
        """List platform_user members by status.

        Args:
            status: PlatformUser status to filter by
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of platform_user entities
        """
        result = await self.db.execute(
            select(PlatformUser).where(PlatformUser.status == status).limit(limit).offset(offset)
        )
        return list(result.scalars().all())
