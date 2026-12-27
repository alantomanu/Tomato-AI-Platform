"""Integration test configuration and fixtures.

This module provides shared fixtures for integration testing across:
- Database (PostgreSQL)
- Cache (Redis)
- Messaging (Redis Streams)
- Email (mocked provider)

Architecture:
- Tests use real database and messaging infrastructure
- Only external providers (email) are mocked
- Each test gets isolated transaction
- Background tasks can be tested with real workers
"""

import os
import uuid
from collections.abc import AsyncGenerator
from datetime import datetime
from typing import Any

import pytest
from infrastructure.adapters.auth.jwt_handler import JWTHandler
from infrastructure.adapters.cache.session_store import RedisSessionStore
from infrastructure.adapters.database.email_delivery_config_repository import (
    EmailDeliveryConfigRepository,
)
from infrastructure.adapters.database.email_template_repository import (
    EmailTemplateRepository,
)
from infrastructure.adapters.database.magic_link_repository import (
    MagicLinkTokenRepository,
)
from infrastructure.adapters.database.platform_user_repository import PlatformUserRepository
from infrastructure.adapters.eventing.outbox_repository_adapter import (
    SQLAlchemyOutboxRepository,
)
from infrastructure.database.models import Base, EmailDeliveryConfig, EmailTemplate, PlatformUser
from redis.asyncio import Redis
from shared.integration_test_env import (
    ensure_integration_test_database_exists,
    resolve_test_database_url,
    seed_integration_bootstrap_rows,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from api.config.jwt_policy_factory import jwt_handler_from_settings
from api.tests.minimal_settings import sample_api_settings


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Apply ``integration`` marker to all tests in this directory."""
    for item in items:
        if "/tests/integration/" in item.nodeid:
            item.add_marker(pytest.mark.integration, append=False)


# Test database configuration (local Docker: fsdp_user; CI sets TEST_DATABASE_URL)
TEST_DATABASE_URL = resolve_test_database_url()

# Test Redis configuration
TEST_REDIS_URL = os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15")


@pytest.fixture(scope="session")
async def test_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Create test database engine.

    Creates all tables at session start and drops them at session end.
    """
    await ensure_integration_test_database_exists()

    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        pool_pre_ping=True,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
        await seed_integration_bootstrap_rows(conn)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture
async def db_session(test_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Per-test session joined to a connection transaction rolled back after the test.

    ``session.commit()`` in tests commits a savepoint only (SQLAlchemy
    ``join_transaction_mode='create_savepoint'``), so data is visible within the
    test but does not persist after teardown.
    """
    async with test_engine.connect() as connection:
        await connection.begin()
        async_session_maker = async_sessionmaker(
            bind=connection,
            class_=AsyncSession,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        async with async_session_maker() as session:
            yield session
        await connection.rollback()


@pytest.fixture
async def redis_client() -> AsyncGenerator[Redis, None]:
    """Create Redis client for testing.

    Flushes test database before and after each test.
    """
    client = Redis.from_url(TEST_REDIS_URL, decode_responses=True)

    # Flush before test
    await client.flushdb()

    yield client

    # Flush after test
    await client.flushdb()
    await client.aclose()


@pytest.fixture
async def session_store(redis_client: Redis) -> RedisSessionStore:
    """Create Redis session store for testing."""
    return RedisSessionStore(redis_client=redis_client)


@pytest.fixture
def jwt_handler() -> JWTHandler:
    """Create JWT handler for testing."""
    return jwt_handler_from_settings(sample_api_settings())


# Repository fixtures
@pytest.fixture
def platform_user_repo(db_session: AsyncSession) -> PlatformUserRepository:
    """Create platform_user repository."""
    return PlatformUserRepository(db_session)


@pytest.fixture
def magic_link_repo(db_session: AsyncSession) -> MagicLinkTokenRepository:
    """Create magic link repository."""
    return MagicLinkTokenRepository(db_session)


@pytest.fixture
def outbox_repo(db_session: AsyncSession) -> SQLAlchemyOutboxRepository:
    """Create outbox repository."""
    return SQLAlchemyOutboxRepository(db_session)


@pytest.fixture
def email_template_repo(db_session: AsyncSession) -> EmailTemplateRepository:
    """Create email template repository."""
    return EmailTemplateRepository(db_session)


@pytest.fixture
def email_delivery_config_repo(db_session: AsyncSession) -> EmailDeliveryConfigRepository:
    """Create email delivery config repository."""
    return EmailDeliveryConfigRepository(db_session)


# Test data fixtures
@pytest.fixture
async def test_platform_user(platform_user_repo: PlatformUserRepository) -> PlatformUser:
    """Create test platform_user member."""
    return await platform_user_repo.create(
        email="test@example.com",
        name="Test PlatformUser",
    )


@pytest.fixture
async def test_email_template(
    db_session: AsyncSession,
    email_template_repo: EmailTemplateRepository,
) -> EmailTemplate:
    """Create test email template."""
    template_data = EmailTemplate(
        id=uuid.uuid4(),
        client_id="default",
        template_key="auth.magic_link",
        subject="Your Magic Link",
        body_html="<p>Click here: {{ magic_link_url }}</p>",
        body_text="Click here: {{ magic_link_url }}",
        variables_schema={
            "magic_link_url": {"type": "string", "required": True},
            "expires_in_minutes": {"type": "integer", "required": True},
        },
        is_active=True,
        version=1,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db_session.add(template_data)
    await db_session.flush()

    return template_data


@pytest.fixture
async def test_email_config(
    db_session: AsyncSession,
    email_delivery_config_repo: EmailDeliveryConfigRepository,
) -> EmailDeliveryConfig:
    """Create test email delivery configuration."""
    config_data = EmailDeliveryConfig(
        id=uuid.uuid4(),
        client_id="default",
        from_email="noreply@example.com",
        from_name="PlatformUser Platform",
        reply_to="support@example.com",
        bcc_list=["admin@example.com"],
        cc_list=[],
        provider_config_ref="test_provider",
        is_active=True,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )

    db_session.add(config_data)
    await db_session.flush()

    return config_data


# Helper utilities
class TestHelpers:
    """Collection of helper methods for integration tests."""

    @staticmethod
    def generate_test_email() -> str:
        """Generate unique test email."""
        return f"test_{uuid.uuid4().hex[:8]}@example.com"

    @staticmethod
    def generate_magic_link_token() -> str:
        """Generate test magic link token."""
        return f"ml_{uuid.uuid4().hex}"

    @staticmethod
    async def create_platform_user(
        repo: PlatformUserRepository,
        email: str | None = None,
        name: str = "Test PlatformUser",
    ) -> PlatformUser:
        """Helper to create platform_user member."""
        if email is None:
            email = TestHelpers.generate_test_email()

        return await repo.create(email=email, name=name)

    @staticmethod
    async def count_outbox_events(
        db_session: AsyncSession,
        status: str | None = None,
    ) -> int:
        """Count events in outbox by status."""
        if status:
            result = await db_session.execute(
                text("SELECT COUNT(*) FROM event_outbox WHERE status = :status"),
                {"status": status},
            )
        else:
            result = await db_session.execute(
                text("SELECT COUNT(*) FROM event_outbox")
            )
        return result.scalar() or 0

    @staticmethod
    async def get_outbox_events(
        db_session: AsyncSession,
        event_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get events from outbox."""
        if event_type:
            result = await db_session.execute(
                text(
                    "SELECT event_id, event_type, payload, status FROM event_outbox "
                    "WHERE event_type = :event_type ORDER BY created_at"
                ),
                {"event_type": event_type},
            )
        else:
            result = await db_session.execute(
                text(
                    "SELECT event_id, event_type, payload, status FROM event_outbox "
                    "ORDER BY created_at"
                )
            )

        rows = result.fetchall()
        return [
            {
                "event_id": row[0],
                "event_type": row[1],
                "payload": row[2],
                "status": row[3],
            }
            for row in rows
        ]

    @staticmethod
    async def clear_outbox(db_session: AsyncSession) -> None:
        """Clear all events from outbox."""
        await db_session.execute(text("DELETE FROM event_outbox"))
        await db_session.commit()


@pytest.fixture
def test_helpers() -> TestHelpers:
    """Provide test helpers."""
    return TestHelpers()


# Mock email provider fixture
class MockEmailProvider:
    """Mock email provider for testing.

    Captures sent emails for verification instead of actually sending them.
    """

    def __init__(self):
        self.sent_emails: list[dict[str, Any]] = []
        self.should_fail = False
        self.failure_message = "Mock provider error"

    async def send_email(
        self,
        to_email: str,
        subject: str,
        body_html: str | None = None,
        body_text: str | None = None,
        from_email: str | None = None,
        from_name: str | None = None,
        reply_to: str | None = None,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
    ) -> dict[str, Any]:
        """Mock email sending."""
        if self.should_fail:
            raise Exception(self.failure_message)

        email_data = {
            "to": to_email,
            "subject": subject,
            "body_html": body_html,
            "body_text": body_text,
            "from_email": from_email,
            "from_name": from_name,
            "reply_to": reply_to,
            "cc": cc or [],
            "bcc": bcc or [],
            "sent_at": datetime.utcnow(),
            "message_id": f"mock_{uuid.uuid4().hex}",
        }

        self.sent_emails.append(email_data)

        return {
            "success": True,
            "message_id": email_data["message_id"],
        }

    def reset(self) -> None:
        """Reset mock state."""
        self.sent_emails = []
        self.should_fail = False
        self.failure_message = "Mock provider error"

    def get_sent_count(self) -> int:
        """Get count of sent emails."""
        return len(self.sent_emails)

    def get_sent_to(self, email: str) -> list[dict[str, Any]]:
        """Get emails sent to specific address."""
        return [e for e in self.sent_emails if e["to"] == email]


@pytest.fixture
def mock_email_provider() -> MockEmailProvider:
    """Provide mock email provider."""
    return MockEmailProvider()
