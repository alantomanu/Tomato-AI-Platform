"""SQLAlchemy implementation of SessionRepository."""

import uuid
from datetime import datetime
from uuid import UUID

from domain.entities.auth import (
    AuthSession,
    DeviceContext,
    SessionId,
    SessionStatus,
    TenantOperatorBrowserSession,
    UserRole,
)
from domain.repositories.auth_repository import SessionRepository as SessionRepositoryProtocol
from domain.value_objects.identifiers import PlatformUserId
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.models import AuthSession as AuthSessionModel


class SessionRepository(SessionRepositoryProtocol):
    """SQLAlchemy implementation of SessionRepository."""

    def __init__(self, db_session: AsyncSession) -> None:
        """Initialize repository with database session."""
        self._db = db_session

    async def save(self, session: AuthSession) -> None:
        """Save or update an authentication session."""
        # Check if session exists
        stmt = select(AuthSessionModel).where(AuthSessionModel.id == session.id.value)
        result = await self._db.execute(stmt)
        db_session = result.scalar_one_or_none()

        # Convert device context to dict for storage
        device_context_dict = None
        if session.device_context:
            device_context_dict = {
                "session_binding_id": session.device_context.session_binding_id,
                "normalized_user_agent": session.device_context.normalized_user_agent,
                "platform": session.device_context.platform,
                "client_hints": session.device_context.client_hints,
                "risk_score": session.device_context.risk_score,
                "metadata": session.device_context.metadata,
            }

        if db_session:
            # Update existing
            db_session.platform_user_id = session.user_id.value
            db_session.session_token = session.id.value
            db_session.refresh_token_hash = session.refresh_token_hash
            db_session.session_binding_id = (
                session.device_context.session_binding_id if session.device_context else None
            )
            db_session.device_context = device_context_dict
            db_session.expires_at = session.expires_at
            db_session.revoked_at = session.revoked_at
            db_session.last_activity_at = session.last_activity
            db_session.last_rotated_at = session.last_rotated_at
            db_session.rotation_version = session.rotation_version
            db_session.suspicious_at = session.suspicious_at
        else:
            # Create new
            db_session = AuthSessionModel(
                id=UUID(session.id.value) if isinstance(session.id.value, str) else session.id.value,
                platform_user_id=session.user_id.value,
                session_token=session.id.value,
                refresh_token_hash=session.refresh_token_hash,
                session_binding_id=(
                    session.device_context.session_binding_id if session.device_context else None
                ),
                device_context=device_context_dict,
                created_at=session.created_at,
                expires_at=session.expires_at,
                revoked_at=session.revoked_at,
                last_activity_at=session.last_activity or session.created_at,
                last_rotated_at=session.last_rotated_at,
                rotation_version=session.rotation_version,
                suspicious_at=session.suspicious_at,
            )
            self._db.add(db_session)

        await self._db.commit()

    async def find_by_id(self, session_id: SessionId) -> AuthSession | None:
        """Find a session by its ID."""
        stmt = select(AuthSessionModel).where(AuthSessionModel.session_token == session_id.value)
        result = await self._db.execute(stmt)
        db_session = result.scalar_one_or_none()

        if not db_session:
            return None

        return self._to_domain_entity(db_session)

    async def find_by_refresh_token_hash(self, refresh_token_hash: str) -> AuthSession | None:
        """Find a session by its refresh token hash."""
        stmt = select(AuthSessionModel).where(
            AuthSessionModel.refresh_token_hash == refresh_token_hash,
            AuthSessionModel.revoked_at.is_(None),
            AuthSessionModel.suspicious_at.is_(None),
        )
        result = await self._db.execute(stmt)
        db_session = result.scalar_one_or_none()

        if not db_session:
            return None

        return self._to_domain_entity(db_session)

    async def find_active_by_user(self, user_id: PlatformUserId) -> list[AuthSession]:
        """Find all active sessions for a user."""
        stmt = (
            select(AuthSessionModel)
            .where(
                AuthSessionModel.platform_user_id == user_id.value,
                AuthSessionModel.revoked_at.is_(None),
                AuthSessionModel.suspicious_at.is_(None),
                AuthSessionModel.expires_at > datetime.utcnow(),
            )
            .order_by(AuthSessionModel.created_at.desc())
        )
        result = await self._db.execute(stmt)
        db_sessions = result.scalars().all()

        return [self._to_domain_entity(db_session) for db_session in db_sessions]

    async def revoke_all_for_user(self, user_id: PlatformUserId, revoked_at: datetime) -> int:
        """Revoke all sessions for a user."""
        stmt = (
            update(AuthSessionModel)
            .where(
                AuthSessionModel.platform_user_id == user_id.value,
                AuthSessionModel.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        result = await self._db.execute(stmt)
        await self._db.commit()
        return result.rowcount or 0

    async def delete_expired(self, before: datetime) -> int:
        """Delete expired sessions."""
        stmt = select(AuthSessionModel).where(AuthSessionModel.expires_at < before)
        result = await self._db.execute(stmt)
        db_sessions = result.scalars().all()

        count = len(db_sessions)
        for db_session in db_sessions:
            await self._db.delete(db_session)

        await self._db.commit()
        return count

    async def delete_by_id(self, session_id: SessionId) -> bool:
        """Delete a session by its ID."""
        stmt = select(AuthSessionModel).where(AuthSessionModel.session_token == session_id.value)
        result = await self._db.execute(stmt)
        db_session = result.scalar_one_or_none()

        if not db_session:
            return False

        await self._db.delete(db_session)
        await self._db.commit()
        return True

    async def mark_suspicious(self, session_id: SessionId, current_time: datetime) -> bool:
        """Mark a session as suspicious and revoke it."""
        stmt = (
            update(AuthSessionModel)
            .where(AuthSessionModel.session_token == session_id.value)
            .values(suspicious_at=current_time, revoked_at=current_time)
        )
        result = await self._db.execute(stmt)
        await self._db.commit()
        return (result.rowcount or 0) > 0

    async def list_active_operator_sessions_for_tenant(
        self,
        tenant_id: uuid.UUID,
    ) -> list[TenantOperatorBrowserSession]:
        """Not used for legacy ORM session rows; clean-auth table drives portal sessions."""
        _ = tenant_id
        return []

    def _to_domain_entity(self, db_session: AuthSessionModel) -> AuthSession:
        """Convert database model to domain entity."""
        # Reconstruct device context
        device_context = None
        if db_session.device_context:
            device_context = DeviceContext(
                session_binding_id=db_session.device_context["session_binding_id"],
                normalized_user_agent=db_session.device_context.get("normalized_user_agent"),
                platform=db_session.device_context.get("platform"),
                client_hints=db_session.device_context.get("client_hints", {}),
                risk_score=db_session.device_context.get("risk_score", 0.0),
                metadata=db_session.device_context.get("metadata", {}),
            )

        # Determine status
        status = SessionStatus.ACTIVE
        if db_session.revoked_at is not None:
            status = SessionStatus.REVOKED
        elif db_session.expires_at < datetime.utcnow():
            status = SessionStatus.EXPIRED

        return AuthSession(
            id=SessionId(value=db_session.session_token),
            user_id=PlatformUserId(value=db_session.platform_user_id),
            role=UserRole.MEMBER,  # Default role, could be enhanced to store role in DB
            created_at=db_session.created_at.replace(tzinfo=None),
            expires_at=db_session.expires_at.replace(tzinfo=None),
            refresh_token_hash=db_session.refresh_token_hash,
            device_context=device_context,
            status=status,
            revoked_at=db_session.revoked_at.replace(tzinfo=None) if db_session.revoked_at else None,
            last_activity=(
                db_session.last_activity_at.replace(tzinfo=None) if db_session.last_activity_at else None
            ),
            last_rotated_at=(
                db_session.last_rotated_at.replace(tzinfo=None) if db_session.last_rotated_at else None
            ),
            suspicious_at=(
                db_session.suspicious_at.replace(tzinfo=None) if db_session.suspicious_at else None
            ),
            rotation_version=db_session.rotation_version,
        )
