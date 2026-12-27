"""Hosted Postgres URLs must resolve to the asyncpg driver."""

import pytest

from py_config.database_url import to_asyncpg_database_url


def test_render_postgresql_url_uses_asyncpg() -> None:
    url = to_asyncpg_database_url(
        "postgresql://tomato_user:secret@dpg-example-a/tomato_db"
    )
    assert url == "postgresql+asyncpg://tomato_user:secret@dpg-example-a/tomato_db"


def test_postgres_scheme_and_asyncpg_url_are_accepted() -> None:
    assert to_asyncpg_database_url("postgres://u:p@localhost/db").startswith(
        "postgresql+asyncpg://"
    )
    already = "postgresql+asyncpg://u:p@localhost/db"
    assert to_asyncpg_database_url(already) == already


def test_sslmode_query_is_stripped_for_asyncpg() -> None:
    url = to_asyncpg_database_url(
        "postgresql://u:p@localhost/db?sslmode=require&application_name=api"
    )
    assert url.startswith("postgresql+asyncpg://")
    assert "sslmode" not in url
    assert "application_name=api" in url


def test_invalid_database_url_is_rejected() -> None:
    with pytest.raises(ValueError, match="database_url"):
        to_asyncpg_database_url("mysql://localhost/db")
