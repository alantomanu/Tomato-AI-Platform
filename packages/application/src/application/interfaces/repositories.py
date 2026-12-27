"""Repository interfaces for domain entity persistence."""

from typing import Any, Protocol


class IPlatformUserRepository(Protocol):
    """Interface for PlatformUser entity persistence."""

    async def get_by_id(self, platform_user_id: str) -> dict[str, Any] | None:
        """Retrieve platform_user by ID."""
        ...

    async def save(self, platform_user: dict[str, Any]) -> None:
        """Save platform_user entity."""
        ...

    async def update(self, platform_user_id: str, updates: dict[str, Any]) -> None:
        """Update platform_user entity."""
        ...

    async def find_by_email(self, email: str) -> dict[str, Any] | None:
        """Find platform_user by email."""
        ...
