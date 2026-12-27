"""Alembic environment configuration (sync engine for migrations)."""

from __future__ import annotations

import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from infrastructure.adapters.database.models import Base
from sqlalchemy import engine_from_config, pool

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

config = context.config

if load_dotenv is not None:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _alembic_sync_database_url() -> str:
    """
    Build a synchronous SQLAlchemy URL for Alembic.

    The API uses asyncpg at runtime; Alembic runs migrations on a sync engine,
    so we normalize to the psycopg (v3) driver bundled as `psycopg[binary]`.
    """
    raw = (os.environ.get("API_DATABASE_URL") or config.get_main_option("sqlalchemy.url") or "").strip()
    if not raw:
        raise RuntimeError(
            "Database URL not set. Export API_DATABASE_URL (see apps/api/.env.example) "
            "or set sqlalchemy.url in alembic.ini."
        )
    if "+asyncpg" in raw:
        return raw.replace("+asyncpg", "+psycopg", 1)
    if raw.startswith("postgresql://") and "+" not in raw.split("://", 1)[0]:
        return raw.replace("postgresql://", "postgresql+psycopg://", 1)
    if raw.startswith("postgres://") and "+" not in raw.split("://", 1)[0]:
        return raw.replace("postgres://", "postgresql+psycopg://", 1)
    return raw


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = _alembic_sync_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    configuration = dict(config.get_section(config.config_ini_section) or {})
    configuration["sqlalchemy.url"] = _alembic_sync_database_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
