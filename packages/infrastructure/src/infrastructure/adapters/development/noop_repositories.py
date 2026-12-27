"""No-op repository implementations for development."""

from typing import Any


class NoopPlatformUserRepository:
    """Placeholder platform_user repository."""

    async def get_by_id(self, platform_user_id: str) -> dict[str, Any] | None:
        """Return placeholder platform_user data."""
        return {
            "id": platform_user_id,
            "name": "Test PlatformUser",
            "email": "member@example.com",
            "status": "active",
        }

    async def save(self, platform_user: dict[str, Any]) -> None:
        """No-op save."""
        pass

    async def update(self, platform_user_id: str, updates: dict[str, Any]) -> None:
        """No-op update."""
        pass

    async def find_by_email(self, email: str) -> dict[str, Any] | None:
        """Return placeholder platform_user data."""
        return None
