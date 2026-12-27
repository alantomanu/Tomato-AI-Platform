"""Render postgresql:// URLs must open with the asyncpg dialect."""

from api.security.database import create_secure_engine


def test_create_secure_engine_rewrites_hosted_postgres_url() -> None:
    engine = create_secure_engine(
        "postgresql://tomato_user:secret@localhost:5432/tomato_db",
        enable_ssl=False,
        pool_size=1,
        max_overflow=0,
    )
    assert engine.url.drivername == "postgresql+asyncpg"
    engine.sync_engine.dispose()
