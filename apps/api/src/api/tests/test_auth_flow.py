"""Integration tests for authentication flow.

These tests validate the end-to-end authentication flow including:
- Magic link generation and validation
- Session creation and management
- JWT token operations
- Redis caching
- Database persistence
"""

from datetime import datetime, timedelta

import pytest
from infrastructure.adapters.cache.session_store import SessionData
from infrastructure.adapters.database.magic_link_repository import MagicLinkTokenRepository
from infrastructure.adapters.database.platform_user_repository import PlatformUserRepository
from infrastructure.database.models import (
    Base,
    MagicLinkToken,
    PlatformRole,
    PlatformUser,
    UserPlatformRole,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from api.config.jwt_policy_factory import jwt_handler_from_settings
from api.tests.minimal_settings import sample_api_settings


@pytest.fixture
async def db_session():
    """Create a test database session."""
    # Use in-memory SQLite for testing
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    # Create only tables exercised by these repository tests (full metadata uses PostgreSQL JSONB).
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: Base.metadata.create_all(
                sync_conn,
                tables=[
                    PlatformRole.__table__,
                    PlatformUser.__table__,
                    UserPlatformRole.__table__,
                    MagicLinkToken.__table__,
                ],
            )
        )

    # Create session factory
    async_session = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    async with async_session() as seed:
        seed.add(PlatformRole(role_key="member"))
        await seed.commit()

    async with async_session() as session:
        yield session
        await session.rollback()

    await engine.dispose()


class TestJWTHandler:
    """Test JWT token operations."""

    def test_create_access_token(self):
        """Test access token creation."""
        handler = jwt_handler_from_settings(sample_api_settings())

        token = handler.create_access_token(
            platform_user_id="123e4567-e89b-12d3-a456-426614174000",
            email="test@example.com",
            session_id="abc-def-ghi",
        )

        assert token is not None
        assert isinstance(token, str)
        assert len(token) > 0

    def test_decode_valid_token(self):
        """Test decoding valid token."""
        handler = jwt_handler_from_settings(sample_api_settings())

        platform_user_id = "123e4567-e89b-12d3-a456-426614174000"
        email = "test@example.com"
        session_id = "abc-def-ghi"

        token = handler.create_access_token(
            platform_user_id=platform_user_id,
            email=email,
            session_id=session_id,
        )

        payload = handler.decode_token(token)

        assert payload is not None
        assert payload.sub == platform_user_id
        assert payload.email == email
        assert payload.session_id == session_id
        assert payload.token_type == "access"

    def test_verify_token_type(self):
        """Test token type verification."""
        handler = jwt_handler_from_settings(sample_api_settings())

        access_token = handler.create_access_token(
            platform_user_id="123",
            email="test@example.com",
            session_id="abc",
        )

        refresh_token = handler.create_refresh_token(
            platform_user_id="123",
            session_id="abc",
        )

        # Access token should verify as access
        assert handler.verify_token(access_token, "access") is not None

        # Refresh token should verify as refresh
        assert handler.verify_token(refresh_token, "refresh") is not None

        # Cross-verification should fail
        assert handler.verify_token(access_token, "refresh") is None
        assert handler.verify_token(refresh_token, "access") is None

    def test_expired_token(self):
        """Test expired token handling."""
        handler = jwt_handler_from_settings(sample_api_settings())

        # Create token that expires immediately
        token = handler.create_access_token(
            platform_user_id="123",
            email="test@example.com",
            session_id="abc",
            expires_delta=timedelta(seconds=-1),  # Already expired
        )

        # Should fail to decode
        payload = handler.decode_token(token)
        assert payload is None


class TestSessionData:
    """Test session data operations."""

    def test_session_data_creation(self):
        """Test creating session data."""
        now = datetime.utcnow()
        expires = now + timedelta(hours=24)

        session = SessionData(
            session_id="test-session",
            platform_user_id="test-platform-user",
            email="test@example.com",
            created_at=now,
            expires_at=expires,
        )

        assert session.session_id == "test-session"
        assert session.platform_user_id == "test-platform-user"
        assert session.email == "test@example.com"
        assert session.is_valid is True

    def test_session_data_serialization(self):
        """Test session data to/from dict."""
        now = datetime.utcnow()
        expires = now + timedelta(hours=24)

        original = SessionData(
            session_id="test-session",
            platform_user_id="test-platform-user",
            email="test@example.com",
            created_at=now,
            expires_at=expires,
        )

        # Convert to dict and back
        data = original.to_dict()
        restored = SessionData.from_dict(data)

        assert restored.session_id == original.session_id
        assert restored.platform_user_id == original.platform_user_id
        assert restored.email == original.email
        assert restored.revoked == original.revoked

    def test_expired_session(self):
        """Test expired session detection."""
        now = datetime.utcnow()
        past = now - timedelta(hours=1)

        session = SessionData(
            session_id="test-session",
            platform_user_id="test-platform-user",
            email="test@example.com",
            created_at=past,
            expires_at=past,  # Already expired
        )

        assert session.is_valid is False

    def test_revoked_session(self):
        """Test revoked session detection."""
        now = datetime.utcnow()
        expires = now + timedelta(hours=24)

        session = SessionData(
            session_id="test-session",
            platform_user_id="test-platform-user",
            email="test@example.com",
            created_at=now,
            expires_at=expires,
            revoked=True,
        )

        assert session.is_valid is False


@pytest.mark.asyncio
class TestPlatformUserRepository:
    """Test platform_user repository operations."""

    async def test_create_platform_user(self, db_session):
        """Test creating a platform_user member."""
        repo = PlatformUserRepository(db_session)

        platform_user = await repo.create(
            email="test@example.com",
            name="Test PlatformUser",
        )

        assert platform_user.id is not None
        assert platform_user.email == "test@example.com"
        assert platform_user.name == "Test PlatformUser"
        assert platform_user.status == "active"

    async def test_get_by_email(self, db_session):
        """Test getting platform_user by email."""
        repo = PlatformUserRepository(db_session)

        # Create platform_user
        created = await repo.create(
            email="test@example.com",
            name="Test PlatformUser",
        )

        # Get by email
        found = await repo.get_by_email("test@example.com")

        assert found is not None
        assert found.id == created.id
        assert found.email == created.email

    async def test_find_or_create(self, db_session):
        """Test find or create platform_user."""
        repo = PlatformUserRepository(db_session)

        # First call should create
        platform_user1 = await repo.find_or_create_by_email(
            email="test@example.com",
            name="Test PlatformUser",
        )

        assert platform_user1.id is not None

        # Second call should find existing
        platform_user2 = await repo.find_or_create_by_email(
            email="test@example.com",
            name="Different Name",
        )

        assert platform_user2.id == platform_user1.id
        assert platform_user2.name == platform_user1.name  # Should keep original name


@pytest.mark.asyncio
class TestMagicLinkRepository:
    """Test magic link repository operations."""

    async def test_create_magic_link(self, db_session):
        """Test creating a magic link token."""
        platform_user_repo = PlatformUserRepository(db_session)
        magic_repo = MagicLinkTokenRepository(db_session)

        # Create platform_user first
        platform_user = await platform_user_repo.create(
            email="test@example.com",
            name="Test PlatformUser",
        )

        # Create magic link
        magic_link = await magic_repo.create(
            platform_user_id=platform_user.id,
            email=platform_user.email,
            expires_in_minutes=15,
        )

        assert magic_link.id is not None
        assert magic_link.token is not None
        assert magic_link.platform_user_id == platform_user.id
        assert magic_link.used_at is None
        assert magic_link.is_valid is True

    async def test_get_valid_token(self, db_session):
        """Test getting valid token."""
        platform_user_repo = PlatformUserRepository(db_session)
        magic_repo = MagicLinkTokenRepository(db_session)

        # Create platform_user and token
        platform_user = await platform_user_repo.create(
            email="test@example.com",
            name="Test PlatformUser",
        )
        created = await magic_repo.create(
            platform_user_id=platform_user.id,
            email=platform_user.email,
        )

        # Get valid token
        found = await magic_repo.get_valid_token(created.token)

        assert found is not None
        assert found.id == created.id

    async def test_mark_as_used(self, db_session):
        """Test marking token as used."""
        platform_user_repo = PlatformUserRepository(db_session)
        magic_repo = MagicLinkTokenRepository(db_session)

        # Create platform_user and token
        platform_user = await platform_user_repo.create(
            email="test@example.com",
            name="Test PlatformUser",
        )
        token = await magic_repo.create(
            platform_user_id=platform_user.id,
            email=platform_user.email,
        )

        # Mark as used
        await magic_repo.mark_as_used(token.id)
        await db_session.commit()

        # Should no longer be valid
        found = await magic_repo.get_valid_token(token.token)
        assert found is None


def test_placeholder():
    """Placeholder test to ensure tests run."""
    assert True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
