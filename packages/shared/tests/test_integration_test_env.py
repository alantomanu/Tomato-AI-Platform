from shared.integration_test_env import resolve_test_database_url


def test_resolve_test_database_url_honors_explicit_env(monkeypatch) -> None:
    monkeypatch.setenv(
        "TEST_DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/fsdp_platform_test",
    )
    assert (
        resolve_test_database_url()
        == "postgresql+asyncpg://postgres:postgres@localhost:5432/fsdp_platform_test"
    )


def test_resolve_test_database_url_local_compose_defaults(monkeypatch) -> None:
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_USER", raising=False)
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    monkeypatch.delenv("POSTGRES_HOST", raising=False)
    monkeypatch.delenv("POSTGRES_PORT", raising=False)
    monkeypatch.delenv("POSTGRES_TEST_DB", raising=False)
    assert (
        resolve_test_database_url()
        == "postgresql+asyncpg://fsdp_user:fsdp_password@localhost:5432/fsdp_platform_test"
    )


def test_resolve_test_database_url_from_postgres_env(monkeypatch) -> None:
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)
    monkeypatch.setenv("POSTGRES_USER", "ci_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "ci_pass")
    monkeypatch.setenv("POSTGRES_HOST", "db.internal")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    monkeypatch.setenv("POSTGRES_TEST_DB", "custom_test")
    assert (
        resolve_test_database_url()
        == "postgresql+asyncpg://ci_user:ci_pass@db.internal:5433/custom_test"
    )
