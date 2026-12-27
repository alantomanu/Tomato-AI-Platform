"""Database session management for async SQLAlchemy with security hardening."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from typing import TYPE_CHECKING

from py_config import DatabaseSettings
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
)

from api.config.settings import load_settings
from api.security.database import create_secure_engine

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# Global engine and session factory
_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def create_engine() -> AsyncEngine:
    """Create and configure async SQLAlchemy engine with security hardening.

    Returns:
        Configured async engine with connection pooling and TLS/SSL enforcement
    """
    settings = load_settings()
    db_pool = DatabaseSettings(url=settings.database_url)

    # Use secure engine creator with TLS/SSL enforcement
    engine = create_secure_engine(
        database_url=settings.database_url,
        enable_ssl=settings.database_enable_ssl,
        ssl_mode="require",  # Require SSL for production
        pool_size=db_pool.pool_size,
        max_overflow=db_pool.max_overflow,
        pool_pre_ping=True,
        pool_recycle=db_pool.pool_recycle,
        pool_timeout=db_pool.pool_timeout,
        echo=settings.is_development(),
    )

    logger.info(
        "Database engine created with security hardening",
        extra={
            "ssl_enabled": settings.database_enable_ssl,
            "pool_size": db_pool.pool_size,
            "max_overflow": db_pool.max_overflow,
            "pool_timeout": db_pool.pool_timeout,
        },
    )

    return engine


def get_engine() -> AsyncEngine:
    """Get or create the global database engine.

    Returns:
        Global async engine instance
    """
    global _engine
    if _engine is None:
        _engine = create_engine()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Get or create the global session factory.

    Returns:
        Global session factory for creating database sessions
    """
    global _session_factory
    if _session_factory is None:
        engine = get_engine()
        _session_factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )
    return _session_factory


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for database sessions.

    Yields:
        Database session for a single request

    Usage:
        @app.get("/items")
        async def get_items(db: AsyncSession = Depends(get_session)):
            result = await db.execute(select(Item))
            return result.scalars().all()
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_database() -> None:
    """Initialize database schema.

    Creates all tables defined in the Base metadata.
    This is typically used for development and testing.
    For production, use Alembic migrations instead.
    """
    import infrastructure.database  # noqa: F401 — register outbox / legacy tables on metadata
    from infrastructure.database.models import Base

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_database() -> None:
    """Drop all database tables.

    WARNING: This will delete all data!
    Only use for testing and development.
    """
    import infrastructure.database  # noqa: F401
    from infrastructure.database.models import Base

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def close_database() -> None:
    """Close database connections and dispose of the engine."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
    _session_factory = None
