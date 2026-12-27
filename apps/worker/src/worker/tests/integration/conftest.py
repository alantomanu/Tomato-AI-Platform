"""Test fixtures for background jobs integration tests."""

import os
from collections.abc import AsyncGenerator

import pytest
from infrastructure.database.models import Base
from redis.asyncio import Redis
from shared.integration_test_env import (
    ensure_integration_test_database_exists,
    resolve_test_database_url,
    seed_integration_bootstrap_rows,
)
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# Test database configuration (local Docker: fsdp_user; CI sets TEST_DATABASE_URL)
TEST_DATABASE_URL = resolve_test_database_url()

# Test Redis configuration
TEST_REDIS_URL = os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Apply ``integration`` marker to all tests in this directory."""
    for item in items:
        if "/tests/integration/" in item.nodeid:
            item.add_marker(pytest.mark.integration, append=False)


@pytest.fixture(scope="session")
async def test_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Create test database engine."""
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
    """Per-test session; outer connection transaction is rolled back after the test."""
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
    """Create Redis client for testing."""
    client = Redis.from_url(TEST_REDIS_URL, decode_responses=True)
    await client.flushdb()
    yield client
    await client.flushdb()
    await client.aclose()
