"""Tomato gateway schema migration checks against local Postgres."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import asyncpg
import pytest
from infrastructure.database.tomato_models import TOMATO_TABLE_NAMES
from shared.integration_test_env import resolve_test_database_url
from sqlalchemy import text
from sqlalchemy.engine.url import make_url
from sqlalchemy.ext.asyncio import create_async_engine

pytestmark = pytest.mark.integration

_API_ROOT = Path(__file__).resolve().parents[4]
_SCHEMA_TEST_DB = "fsdp_platform_schema_test"
_DB_NAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*$")


def _schema_test_database_url() -> str:
    url = make_url(resolve_test_database_url())
    return url.set(database=_SCHEMA_TEST_DB).render_as_string(hide_password=False)


async def _connect_maintenance() -> asyncpg.Connection:
    url = make_url(resolve_test_database_url())
    maintenance_db = os.getenv("POSTGRES_DB", "fsdp_platform")
    if not _DB_NAME_RE.fullmatch(maintenance_db):
        raise ValueError(f"Unsafe maintenance database name: {maintenance_db!r}")
    return await asyncpg.connect(
        host=url.host or "localhost",
        port=url.port or 5432,
        user=url.username,
        password=url.password,
        database=maintenance_db,
    )


async def _reset_schema_test_database() -> None:
    if not _DB_NAME_RE.fullmatch(_SCHEMA_TEST_DB):
        raise ValueError(f"Unsafe schema test database name: {_SCHEMA_TEST_DB!r}")
    connection = await _connect_maintenance()
    try:
        await connection.execute(
            f"""
            SELECT pg_terminate_backend(pid)
            FROM pg_stat_activity
            WHERE datname = '{_SCHEMA_TEST_DB}' AND pid <> pg_backend_pid()
            """
        )
        await connection.execute(f'DROP DATABASE IF EXISTS "{_SCHEMA_TEST_DB}"')
        await connection.execute(f'CREATE DATABASE "{_SCHEMA_TEST_DB}"')
    finally:
        await connection.close()


def _upgrade_schema_test_database() -> None:
    env = os.environ.copy()
    env["API_DATABASE_URL"] = _schema_test_database_url()
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=_API_ROOT,
        env=env,
        check=True,
    )


@pytest.mark.asyncio
async def test_alembic_creates_tomato_schema_without_vector_index() -> None:
    await _reset_schema_test_database()
    _upgrade_schema_test_database()
    _upgrade_schema_test_database()

    engine = create_async_engine(_schema_test_database_url())
    try:
        async with engine.connect() as connection:
            rows = await connection.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            )
            tables = {row[0] for row in rows}
            embedding = await connection.execute(
                text(
                    """
                    SELECT format_type(a.atttypid, a.atttypmod)
                    FROM pg_attribute a
                    JOIN pg_class c ON c.oid = a.attrelid
                    WHERE c.relname = 'semantic_cache'
                      AND a.attname = 'embedding'
                      AND a.attnum > 0
                    """
                )
            )
            indexes = await connection.execute(
                text("SELECT indexdef FROM pg_indexes WHERE tablename = 'semantic_cache'")
            )
            providers = await connection.execute(
                text("SELECT slug, credential_ref FROM providers ORDER BY slug")
            )
            revision = await connection.execute(text("SELECT version_num FROM alembic_version"))
            pricing_exclusion = await connection.execute(
                text(
                    """
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = 'excl_model_pricing_no_overlap'
                    """
                )
            )
            rpd_column = await connection.execute(
                text(
                    """
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_name = 'provider_rate_limits'
                      AND column_name = 'requests_per_day'
                    """
                )
            )

        missing = [name for name in TOMATO_TABLE_NAMES if name not in tables]
        assert missing == []
        assert "users" not in tables
        assert "magic_links" not in tables
        assert "email_templates" not in tables
        assert "api_applications" in tables
        assert embedding.scalar_one() == "vector(3072)"
        index_defs = [row[0].lower() for row in indexes]
        assert not any("hnsw" in definition or "ivfflat" in definition for definition in index_defs)
        assert list(providers) == [("gemini", "GEMINI_API_KEY"), ("groq", "GROQ_API_KEY")]
        assert revision.scalar_one() == "tomato007_thinking_tokens"
        assert pricing_exclusion.scalar_one() == 1
        assert rpd_column.scalar_one() == 1
    finally:
        await engine.dispose()
        connection = await _connect_maintenance()
        try:
            await connection.execute(
                f"""
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = '{_SCHEMA_TEST_DB}' AND pid <> pg_backend_pid()
                """
            )
            await connection.execute(f'DROP DATABASE IF EXISTS "{_SCHEMA_TEST_DB}"')
        finally:
            await connection.close()
