"""Defaults for integration tests against local Docker or CI Postgres."""

from __future__ import annotations

import os
import re

_TEST_DATABASE_NAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*$")


def resolve_test_database_url() -> str:
    """Return the integration-test database URL.

    Honors ``TEST_DATABASE_URL`` when set (CI sets ``postgres:postgres``).
    Otherwise builds from ``POSTGRES_*`` env vars aligned with
    ``infra/compose/.env.example`` (``fsdp_user`` / ``fsdp_password``).
    """
    explicit = os.getenv("TEST_DATABASE_URL")
    if explicit:
        return explicit

    user = os.getenv("POSTGRES_USER", "fsdp_user")
    password = os.getenv("POSTGRES_PASSWORD", "fsdp_password")
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    database = os.getenv("POSTGRES_TEST_DB", "fsdp_platform_test")
    return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{database}"


def _integration_test_db_name() -> str:
    from sqlalchemy.engine.url import make_url

    url = make_url(resolve_test_database_url())
    database = url.database
    if not database or not _TEST_DATABASE_NAME_RE.fullmatch(database):
        raise ValueError(f"Unsafe or missing integration test database name: {database!r}")
    return database


async def ensure_integration_test_database_exists() -> None:
    """Create the integration test database on local Postgres when missing.

    Skips in CI (GitHub Actions creates ``fsdp_platform_test`` via the service
    container). Connects to the maintenance DB (``POSTGRES_DB``, default
    ``fsdp_platform``) using the same credentials as integration tests.
    """
    if os.getenv("SKIP_ENSURE_INTEGRATION_TEST_DATABASE", "").lower() in {
        "1",
        "true",
        "yes",
    }:
        return
    if os.getenv("GITHUB_ACTIONS") or os.getenv("CI"):
        await _ensure_test_database_extensions()
        return

    test_db = _integration_test_db_name()
    maintenance_db = os.getenv("POSTGRES_DB", "fsdp_platform")
    if not _TEST_DATABASE_NAME_RE.fullmatch(maintenance_db):
        raise ValueError(f"Unsafe maintenance database name: {maintenance_db!r}")

    import asyncpg
    from sqlalchemy.engine.url import make_url

    url = make_url(resolve_test_database_url())
    conn = await asyncpg.connect(
        host=url.host or "localhost",
        port=url.port or 5432,
        user=url.username,
        password=url.password,
        database=maintenance_db,
    )
    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1",
            test_db,
        )
        if exists is None:
            await conn.execute(f'CREATE DATABASE "{test_db}"')
    finally:
        await conn.close()

    await _ensure_test_database_extensions()


async def _ensure_test_database_extensions() -> None:
    """Enable pgvector and btree_gist on the integration-test database."""
    import asyncpg
    from sqlalchemy.engine.url import make_url

    url = make_url(resolve_test_database_url())
    test_db = _integration_test_db_name()
    test_conn = await asyncpg.connect(
        host=url.host or "localhost",
        port=url.port or 5432,
        user=url.username,
        password=url.password,
        database=test_db,
    )
    try:
        await test_conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        await test_conn.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    finally:
        await test_conn.close()


async def seed_integration_bootstrap_rows(connection) -> None:
    """Insert default tenant and platform roles (mirrors baseline Alembic migration)."""
    from sqlalchemy import text

    from shared.tenant_ids import DEFAULT_TENANT_ID

    await connection.execute(
        text(
            """
            INSERT INTO tenants (id, slug, display_name, status)
            VALUES (:id, 'default', 'Default organization', 'active')
            ON CONFLICT (slug) DO NOTHING
            """
        ),
        {"id": DEFAULT_TENANT_ID},
    )
    await connection.execute(
        text(
            """
            INSERT INTO platform_roles (role_key) VALUES
            ('member'), ('admin'), ('super_admin')
            ON CONFLICT (role_key) DO NOTHING
            """
        ),
    )
