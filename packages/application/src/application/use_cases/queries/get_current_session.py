"""Use case for retrieving current session information."""

from datetime import datetime

from domain.entities.auth import SessionId
from domain.errors.auth_errors import SessionExpiredError, SessionNotFoundError, SessionRevokedError
from domain.platform_roles import normalize_stored_platform_roles
from domain.repositories.auth_repository import SessionRepository as AuthSessionRepository
from domain.repositories.platform_user_repository import PlatformUserRepository

from application.dto.auth_dto import SessionDTO
from application.services.session_display_name import (
    effective_portal_role,
    resolve_session_display_name,
)


class GetCurrentSessionUseCase:
    """
    Use case for retrieving current session information.

    Business rules:
    - Session must exist
    - Session must be active (not revoked)
    - Session must not be expired
    - Update last activity timestamp
    """

    def __init__(
        self,
        session_repository: AuthSessionRepository,
        platform_user_repository: PlatformUserRepository,
        auth_super_admin_public_name: str | None = None,
    ) -> None:
        """
        Initialize use case with dependencies.

        Args:
            session_repository: Repository for sessions
            platform_user_repository: Repository for platform_user entities
        """
        self._session_repo = session_repository
        self._platform_user_repo = platform_user_repository
        self._auth_super_admin_public_name = auth_super_admin_public_name

    async def execute(self, session_id: str) -> SessionDTO:
        """
        Execute the get current session use case.

        Args:
            session_id: Session identifier

        Returns:
            Session DTO with current session information

        Raises:
            SessionNotFoundError: If session doesn't exist
            SessionExpiredError: If session has expired
            SessionRevokedError: If session has been revoked
        """
        session_id_obj = SessionId(value=session_id)
        session = await self._session_repo.find_by_id(session_id_obj)

        if not session:
            raise SessionNotFoundError(session_id)

        now = datetime.utcnow()

        # Check if session is expired
        if session.is_expired(now):
            raise SessionExpiredError()

        # Check if session is revoked
        if not session.is_valid(now):
            raise SessionRevokedError()

        # Update last activity
        session.update_activity(now)
        await self._session_repo.save(session)

        # Get platform_user information
        platform_user = await self._platform_user_repo.find_by_id(session.user_id)

        if not platform_user:
            # This shouldn't happen, but handle it gracefully
            raise SessionNotFoundError(f"PlatformUser not found for session {session_id}")

        stored_roles = await self._platform_user_repo.assigned_roles_for(platform_user.id)
        merged_roles = normalize_stored_platform_roles(stored_roles)
        display_name = resolve_session_display_name(
            platform_user.name,
            merged_roles,
            self._auth_super_admin_public_name,
        )
        # Domain session role is not loaded from persistence (see SessionRepository); derive from DB.
        portal_role = effective_portal_role(None, stored_roles)

        return SessionDTO(
            session_id=session.id.value,
            user_id=str(platform_user.id.value),
            email=platform_user.email,
            role=portal_role,
            display_name=display_name,
            created_at=session.created_at,
            expires_at=session.expires_at,
            is_active=session.is_valid(now),
        )
