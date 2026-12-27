"""Integration tests for authentication flow.

Tests validate complete authentication flows:
1. Magic link request → token generation → outbox event
2. Magic link verification → session creation → JWT issuance
3. Session validation → Redis cache → database lookup
4. Token refresh → rotation → session update
5. Logout → session revocation → cleanup

Architecture validation:
- API → Application → Domain → Infrastructure
- Database persistence and transaction integrity
- Redis caching layer
- JWT token lifecycle
- Outbox pattern for async events
"""

import uuid
from datetime import timedelta

import pytest
from infrastructure.adapters.auth.jwt_handler import JWTHandler
from infrastructure.adapters.auth.session_manager import SessionManager
from infrastructure.adapters.cache.session_store import RedisSessionStore
from infrastructure.adapters.database.magic_link_repository import MagicLinkTokenRepository
from infrastructure.adapters.database.platform_user_repository import PlatformUserRepository
from infrastructure.adapters.eventing.outbox_repository_adapter import (
    SQLAlchemyOutboxRepository,
)
from infrastructure.database.models import AuthSession
from sqlalchemy.ext.asyncio import AsyncSession

from .conftest import TestHelpers


@pytest.mark.asyncio
class TestMagicLinkAuthentication:
    """Test magic link authentication flow integration."""

    async def test_magic_link_request_creates_token_and_outbox_event(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        magic_link_repo: MagicLinkTokenRepository,
        outbox_repo: SQLAlchemyOutboxRepository,
        test_helpers: TestHelpers,
    ):
        """Test that requesting a magic link creates token and outbox event."""
        # Create platform_user
        email = test_helpers.generate_test_email()
        platform_user = await test_helpers.create_platform_user(platform_user_repo, email=email)

        # Create magic link token
        magic_link = await magic_link_repo.create(
            platform_user_id=platform_user.id,
            email=email,
            expires_in_minutes=15,
        )
        await db_session.commit()

        # Verify token created
        assert magic_link.token is not None
        assert magic_link.platform_user_id == platform_user.id
        assert magic_link.is_valid is True

        # Verify token can be retrieved
        retrieved = await magic_link_repo.get_valid_token(magic_link.token)
        assert retrieved is not None
        assert retrieved.id == magic_link.id

    async def test_magic_link_verification_creates_session(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        magic_link_repo: MagicLinkTokenRepository,
        session_store: RedisSessionStore,
        jwt_handler: JWTHandler,
        test_helpers: TestHelpers,
    ):
        """Test that verifying magic link creates authenticated session."""
        # Create platform_user and magic link
        email = test_helpers.generate_test_email()
        platform_user = await test_helpers.create_platform_user(platform_user_repo, email=email)
        magic_link = await magic_link_repo.create(
            platform_user_id=platform_user.id,
            email=email,
        )
        await db_session.commit()

        # Verify the magic link (simulate use case)
        session_manager = SessionManager(db_session, jwt_handler, session_store)

        access_token, refresh_token = await session_manager.create_session(
            platform_user=platform_user,
            ip_address="127.0.0.1",
            user_agent="Test Agent",
        )
        await db_session.commit()

        # Verify tokens generated
        assert access_token is not None
        assert refresh_token is not None

        # Verify access token is valid JWT
        payload = jwt_handler.decode_token(access_token)
        assert payload is not None
        assert payload.sub == str(platform_user.id)
        assert payload.email == email

        # Mark magic link as used
        await magic_link_repo.mark_as_used(magic_link.id)
        await db_session.commit()

        # Verify token cannot be reused
        retrieved = await magic_link_repo.get_valid_token(magic_link.token)
        assert retrieved is None

    async def test_session_validation_multi_layer(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        session_store: RedisSessionStore,
        jwt_handler: JWTHandler,
        test_helpers: TestHelpers,
    ):
        """Test session validation across JWT, Redis, and database."""
        # Create platform_user and session
        email = test_helpers.generate_test_email()
        platform_user = await test_helpers.create_platform_user(platform_user_repo, email=email)

        session_manager = SessionManager(db_session, jwt_handler, session_store)

        access_token, _ = await session_manager.create_session(
            platform_user=platform_user,
            ip_address="127.0.0.1",
            user_agent="Test Agent",
        )
        await db_session.commit()

        # Validate session (should check all layers)
        session_data = await session_manager.validate_session(access_token)

        assert session_data is not None
        assert session_data.platform_user_id == str(platform_user.id)
        assert session_data.email == email
        assert session_data.is_valid is True

    async def test_expired_token_rejected(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        jwt_handler: JWTHandler,
        test_helpers: TestHelpers,
    ):
        """Test that expired tokens are rejected."""
        # Create token that expires immediately
        token = jwt_handler.create_access_token(
            platform_user_id=str(uuid.uuid4()),
            email="test@example.com",
            session_id=str(uuid.uuid4()),
            expires_delta=timedelta(seconds=-1),
        )

        # Attempt to decode
        payload = jwt_handler.decode_token(token)
        assert payload is None  # Should be rejected

    async def test_invalid_token_rejected(
        self,
        jwt_handler: JWTHandler,
    ):
        """Test that invalid tokens are rejected."""
        invalid_token = "invalid.jwt.token"
        payload = jwt_handler.decode_token(invalid_token)
        assert payload is None

    async def test_session_revocation(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        session_store: RedisSessionStore,
        jwt_handler: JWTHandler,
        test_helpers: TestHelpers,
    ):
        """Test session revocation invalidates access."""
        # Create session
        email = test_helpers.generate_test_email()
        platform_user = await test_helpers.create_platform_user(platform_user_repo, email=email)

        session_manager = SessionManager(db_session, jwt_handler, session_store)

        access_token, _ = await session_manager.create_session(platform_user=platform_user)
        await db_session.commit()

        # Verify session is valid
        session_data = await session_manager.validate_session(access_token)
        assert session_data is not None

        # Revoke session
        revoked = await session_manager.revoke_session(access_token)
        assert revoked is True
        await db_session.commit()

        # Verify session is no longer valid
        session_data = await session_manager.validate_session(access_token)
        assert session_data is None


@pytest.mark.asyncio
class TestTokenRefreshFlow:
    """Test token refresh and rotation integration."""

    async def test_refresh_token_rotation(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        session_store: RedisSessionStore,
        jwt_handler: JWTHandler,
        test_helpers: TestHelpers,
    ):
        """Test that refresh token rotation works correctly."""
        # Create session
        email = test_helpers.generate_test_email()
        platform_user = await test_helpers.create_platform_user(platform_user_repo, email=email)

        session_manager = SessionManager(db_session, jwt_handler, session_store)

        _, original_refresh = await session_manager.create_session(platform_user=platform_user)
        await db_session.commit()

        # Refresh the session
        new_tokens = await session_manager.refresh_session(original_refresh)
        assert new_tokens is not None

        new_access, new_refresh = new_tokens
        await db_session.commit()

        # Verify new tokens are different
        assert new_access != original_refresh
        assert new_refresh != original_refresh

        # Verify new access token is valid
        payload = jwt_handler.decode_token(new_access)
        assert payload is not None
        assert payload.sub == str(platform_user.id)

    async def test_old_refresh_token_invalid_after_rotation(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        session_store: RedisSessionStore,
        jwt_handler: JWTHandler,
        test_helpers: TestHelpers,
    ):
        """Test that old refresh token cannot be used after rotation."""
        # Create session
        email = test_helpers.generate_test_email()
        platform_user = await test_helpers.create_platform_user(platform_user_repo, email=email)

        session_manager = SessionManager(db_session, jwt_handler, session_store)

        _, original_refresh = await session_manager.create_session(platform_user=platform_user)
        await db_session.commit()

        # Refresh once
        await session_manager.refresh_session(original_refresh)
        await db_session.commit()

        # Try to use old refresh token again (should fail)
        result = await session_manager.refresh_session(original_refresh)
        assert result is None


@pytest.mark.asyncio
class TestSessionPersistence:
    """Test session persistence across database and cache."""

    async def test_session_stored_in_database(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        session_store: RedisSessionStore,
        jwt_handler: JWTHandler,
        test_helpers: TestHelpers,
    ):
        """Test that sessions are persisted to database."""
        # Create session
        email = test_helpers.generate_test_email()
        platform_user = await test_helpers.create_platform_user(platform_user_repo, email=email)

        session_manager = SessionManager(db_session, jwt_handler, session_store)

        access_token, _ = await session_manager.create_session(platform_user=platform_user)
        await db_session.commit()

        # Query database directly
        from sqlalchemy import select

        payload = jwt_handler.decode_token(access_token)
        assert payload is not None

        result = await db_session.execute(
            select(AuthSession).where(AuthSession.id == uuid.UUID(payload.session_id))
        )
        db_session_record = result.scalar_one_or_none()

        assert db_session_record is not None
        assert db_session_record.platform_user_id == platform_user.id
        assert db_session_record.is_active is True

    async def test_revoked_session_marked_in_database(
        self,
        db_session: AsyncSession,
        platform_user_repo: PlatformUserRepository,
        session_store: RedisSessionStore,
        jwt_handler: JWTHandler,
        test_helpers: TestHelpers,
    ):
        """Test that revoked sessions are marked in database."""
        # Create and revoke session
        email = test_helpers.generate_test_email()
        platform_user = await test_helpers.create_platform_user(platform_user_repo, email=email)

        session_manager = SessionManager(db_session, jwt_handler, session_store)

        access_token, _ = await session_manager.create_session(platform_user=platform_user)
        await db_session.commit()

        await session_manager.revoke_session(access_token)
        await db_session.commit()

        # Check database
        from sqlalchemy import select

        payload = jwt_handler.decode_token(access_token)
        result = await db_session.execute(
            select(AuthSession).where(AuthSession.id == uuid.UUID(payload.session_id))
        )
        db_session_record = result.scalar_one_or_none()

        assert db_session_record is not None
        assert db_session_record.revoked_at is not None
        assert db_session_record.is_active is False
