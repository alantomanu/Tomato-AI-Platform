"""Session management combining database, Redis, and JWT."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.adapters.auth.hashing_service import HMACHashingService
from infrastructure.adapters.auth.jwt_handler import JWTHandler
from infrastructure.adapters.cache.session_store import RedisSessionStore, SessionData
from infrastructure.database.datetime_compat import utc_now
from infrastructure.database.models import AuthSession, PlatformUser


class SessionManager:
    """Manages authentication sessions across database, Redis, and JWT.

    Coordinates session lifecycle including creation, validation,
    refresh, and revocation with multi-layer storage strategy.
    """

    def __init__(
        self,
        db: AsyncSession,
        jwt_handler: JWTHandler,
        redis_store: RedisSessionStore | None = None,
    ) -> None:
        """Initialize session manager.

        Args:
            db: Database session
            jwt_handler: JWT handler (must be constructed with ``JwtAuthPolicy`` at the API boundary)
            redis_store: Redis session store (creates new if not provided)
        """
        self.db = db
        self.redis_store = redis_store or RedisSessionStore()
        self.jwt_handler = jwt_handler
        self._token_hasher = HMACHashingService(jwt_handler.auth_policy.secret_key)

    async def create_session(
        self,
        platform_user: PlatformUser,
        ip_address: str | None = None,
        user_agent: str | None = None,
        expires_delta: timedelta | None = None,
    ) -> tuple[str, str]:
        """Create new authentication session.

        Args:
            platform_user: PlatformUser entity
            ip_address: Client IP address
            user_agent: Client user agent
            expires_delta: Optional custom expiration

        Returns:
            Tuple of (access_token, refresh_token)
        """
        if expires_delta is None:
            expires_delta = timedelta(minutes=self.jwt_handler.auth_policy.access_token_expire_minutes)

        # Generate unique session token
        session_token = secrets.token_urlsafe(32)
        session_id = uuid.uuid4()

        # Calculate expiration
        now = datetime.utcnow()
        expires_at = now + expires_delta

        # Create database session record
        db_session = AuthSession(
            id=session_id,
            platform_user_id=platform_user.id,
            session_token=session_token,
            ip_address=ip_address,
            user_agent=user_agent,
            created_at=now,
            expires_at=expires_at,
            last_activity_at=now,
        )
        self.db.add(db_session)
        await self.db.flush()

        # Cache session in Redis
        redis_session = SessionData(
            session_id=str(session_id),
            platform_user_id=str(platform_user.id),
            email=platform_user.email,
            created_at=now,
            expires_at=expires_at,
            revoked=False,
            last_activity_at=now,
        )
        await self.redis_store.save_session(session_token, redis_session)

        # Generate JWT tokens
        access_token = self.jwt_handler.create_access_token(
            platform_user_id=str(platform_user.id),
            email=platform_user.email,
            session_id=str(session_id),
            expires_delta=expires_delta,
        )

        refresh_token = self.jwt_handler.create_refresh_token(
            platform_user_id=str(platform_user.id),
            session_id=str(session_id),
        )

        # Store hashed refresh token in database (never persist plaintext)
        db_session.refresh_token_hash = self._token_hasher.hash(refresh_token)

        return access_token, refresh_token

    async def validate_session(self, access_token: str) -> SessionData | None:
        """Validate session using multi-layer approach.

        1. Decode and verify JWT
        2. Check Redis cache for session
        3. Verify not revoked
        4. Update last activity

        Args:
            access_token: JWT access token

        Returns:
            Session data if valid, None otherwise
        """
        # Decode JWT
        payload = self.jwt_handler.verify_token(access_token, "access")
        if not payload:
            return None

        # Extract session token from database using session_id
        result = await self.db.execute(
            select(AuthSession).where(AuthSession.id == uuid.UUID(payload.session_id))
        )
        db_session = result.scalar_one_or_none()

        if not db_session or not db_session.is_active:
            return None

        # Check Redis cache
        session_data = await self.redis_store.get_session(db_session.session_token)

        if not session_data:
            # Cache miss - rebuild from database
            session_data = SessionData(
                session_id=str(db_session.id),
                platform_user_id=str(db_session.platform_user_id),
                email=payload.email,
                created_at=db_session.created_at,
                expires_at=db_session.expires_at,
                revoked=db_session.revoked_at is not None,
                last_activity_at=db_session.last_activity_at,
            )
            await self.redis_store.save_session(db_session.session_token, session_data)

        if not session_data.is_valid:
            return None

        # Update last activity (async, don't wait)
        await self.redis_store.update_last_activity(db_session.session_token)

        return session_data

    async def refresh_session(self, refresh_token: str) -> tuple[str, str] | None:
        """Refresh session and issue new tokens.

        Args:
            refresh_token: JWT refresh token

        Returns:
            Tuple of (new_access_token, new_refresh_token) or None if invalid
        """
        # Verify refresh token
        payload = self.jwt_handler.verify_token(refresh_token, "refresh")
        if not payload:
            return None

        refresh_token_hash = self._token_hasher.hash(refresh_token)

        # Get session from database
        result = await self.db.execute(
            select(AuthSession)
            .where(AuthSession.id == uuid.UUID(payload.session_id))
            .where(AuthSession.refresh_token_hash == refresh_token_hash)
        )
        db_session = result.scalar_one_or_none()

        if not db_session or not db_session.is_active:
            return None

        # Get platform_user
        platform_user_result = await self.db.execute(
            select(PlatformUser).where(PlatformUser.id == db_session.platform_user_id)
        )
        platform_user = platform_user_result.scalar_one_or_none()

        if not platform_user:
            return None

        # Generate new tokens with same session ID
        access_token = self.jwt_handler.create_access_token(
            platform_user_id=str(platform_user.id),
            email=platform_user.email,
            session_id=str(db_session.id),
        )

        new_refresh_token = self.jwt_handler.create_refresh_token(
            platform_user_id=str(platform_user.id),
            session_id=str(db_session.id),
        )

        # Rotate refresh token hash in database
        db_session.refresh_token_hash = self._token_hasher.hash(new_refresh_token)
        db_session.last_activity_at = utc_now().replace(tzinfo=None)

        # Update Redis cache
        await self.redis_store.update_last_activity(db_session.session_token)

        return access_token, new_refresh_token

    async def revoke_session(self, access_token: str) -> bool:
        """Revoke session across all storage layers.

        Args:
            access_token: JWT access token

        Returns:
            True if session was revoked, False if not found
        """
        # Decode token to get session ID
        payload = self.jwt_handler.decode_token(access_token)
        if not payload:
            return False

        # Get session from database
        result = await self.db.execute(
            select(AuthSession).where(AuthSession.id == uuid.UUID(payload.session_id))
        )
        db_session = result.scalar_one_or_none()

        if not db_session:
            return False

        # Mark as revoked in database
        db_session.revoked_at = datetime.utcnow()

        # Revoke in Redis
        await self.redis_store.revoke_session(db_session.session_token)

        return True

    async def revoke_all_platform_user_sessions(self, platform_user_id: uuid.UUID) -> int:
        """Revoke all sessions for a platform_user member.

        Args:
            platform_user_id: PlatformUser UUID

        Returns:
            Number of sessions revoked
        """
        # Get all active sessions from database
        result = await self.db.execute(
            select(AuthSession)
            .where(AuthSession.platform_user_id == platform_user_id)
            .where(AuthSession.revoked_at.is_(None))
        )
        sessions = result.scalars().all()

        # Revoke each session
        now = datetime.utcnow()
        for session in sessions:
            session.revoked_at = now
            await self.redis_store.revoke_session(session.session_token)

        return len(sessions)

    async def get_platform_user_from_token(self, access_token: str) -> PlatformUser | None:
        """Get platform_user entity from access token.

        Args:
            access_token: JWT access token

        Returns:
            PlatformUser entity if token is valid, None otherwise
        """
        # Validate session first
        session_data = await self.validate_session(access_token)
        if not session_data:
            return None

        # Get platform_user from database
        result = await self.db.execute(
            select(PlatformUser).where(PlatformUser.id == uuid.UUID(session_data.platform_user_id))
        )
        return result.scalar_one_or_none()
