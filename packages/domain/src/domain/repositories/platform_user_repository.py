"""Repository interface for PlatformUser entities."""

import uuid
from typing import Protocol

from domain.entities import PlatformUser
from domain.value_objects import PlatformUserId


class PlatformUserRepository(Protocol):
    """Persistence contract for tenant member (PlatformUser) aggregates."""

    async def find_by_id(self, platform_user_id: PlatformUserId) -> PlatformUser | None:
        ...

    async def find_tenant_id_for_member(self, platform_user_id: PlatformUserId) -> uuid.UUID | None:
        """Return the tenant that owns this member, or ``None`` if unknown."""
        ...

    async def assigned_roles_for(self, platform_user_id: PlatformUserId) -> list[str]:
        ...

    async def update_last_login(self, platform_user_id: PlatformUserId) -> None:
        ...

    async def find_by_email(self, email: str) -> PlatformUser | None:
        ...

    async def find_or_create_by_email(self, email: str) -> PlatformUser:
        ...

    async def save(self, platform_user: PlatformUser) -> None:
        ...

    async def delete(self, platform_user_id: PlatformUserId) -> None:
        ...

    async def list_all(self, limit: int = 100, offset: int = 0) -> list[PlatformUser]:
        ...
