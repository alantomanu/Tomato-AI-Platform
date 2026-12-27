"""Repository interfaces for authentication domain entities."""

import uuid
from datetime import datetime
from typing import Protocol

from domain.entities.auth import AuthSession, MagicLink, SessionId, TenantOperatorBrowserSession
from domain.value_objects.identifiers import PlatformUserId


class MagicLinkRepository(Protocol):
    """
    Repository interface for magic link persistence.

    Following Clean Architecture, the domain layer defines the interface,
    and the infrastructure layer provides the implementation.
    """

    async def save(self, magic_link: MagicLink) -> None:
        """
        Save a magic link.

        Args:
            magic_link: Magic link entity to save
        """
        ...

    async def find_by_token_hash(self, token_hash: str) -> MagicLink | None:
        """
        Find a magic link by its token hash.

        Args:
            token_hash: Hashed token to search for

        Returns:
            Magic link if found, None otherwise
        """
        ...

    async def delete_expired(self, before: datetime) -> int:
        """
        Delete expired magic links.

        Args:
            before: Delete links that expired before this time

        Returns:
            Number of deleted links
        """
        ...

    async def delete_by_email(self, email: str) -> int:
        """
        Delete all magic links for an email address.

        Useful for cleanup when issuing a new link.

        Args:
            email: Email address

        Returns:
            Number of deleted links
        """
        ...


class SessionRepository(Protocol):
    """
    Repository interface for session persistence.

    Following Clean Architecture, the domain layer defines the interface,
    and the infrastructure layer provides the implementation.
    """

    async def save(self, session: AuthSession) -> None:
        """
        Save or update an authentication session.

        Args:
            session: Session entity to save
        """
        ...

    async def find_by_id(self, session_id: SessionId) -> AuthSession | None:
        """
        Find a session by its ID.

        Args:
            session_id: Session identifier

        Returns:
            Session if found, None otherwise
        """
        ...

    async def find_by_refresh_token_hash(self, refresh_token_hash: str) -> AuthSession | None:
        """
        Find a session by its refresh token hash.

        Used for refresh token validation and rotation.

        Args:
            refresh_token_hash: Hashed refresh token

        Returns:
            Session if found, None otherwise
        """
        ...

    async def find_active_by_user(self, user_id: PlatformUserId) -> list[AuthSession]:
        """
        Find all active sessions for a user.

        Args:
            user_id: User identifier

        Returns:
            List of active sessions
        """
        ...

    async def revoke_all_for_user(self, user_id: PlatformUserId, revoked_at: datetime) -> int:
        """
        Revoke all sessions for a user.

        Useful for logout from all devices.

        Args:
            user_id: User identifier
            revoked_at: Revocation timestamp

        Returns:
            Number of sessions revoked
        """
        ...

    async def delete_expired(self, before: datetime) -> int:
        """
        Delete expired sessions.

        Args:
            before: Delete sessions that expired before this time

        Returns:
            Number of deleted sessions
        """
        ...

    async def delete_by_id(self, session_id: SessionId) -> bool:
        """
        Delete a session by its ID.

        Args:
            session_id: Session identifier

        Returns:
            True if session was deleted, False if not found
        """
        ...

    async def list_active_operator_sessions_for_tenant(
        self,
        tenant_id: uuid.UUID,
    ) -> list[TenantOperatorBrowserSession]:
        """
        List active portal sessions for members in a tenant (browser / magic-link flow).

        Implementations that do not support this shape may return an empty list.
        """
        ...

    async def mark_suspicious(self, session_id: SessionId, current_time: datetime) -> bool:
        """
        Mark a session as suspicious and revoke it.

        Used for replay detection and security policy enforcement.

        Args:
            session_id: Session identifier
            current_time: Time when marked suspicious

        Returns:
            True if session was marked, False if not found
        """
        ...
