"""Shared pytest fixtures for backend-api tests."""

from __future__ import annotations

import pytest

from api.config.settings import reset_settings_cache
from api.tests.minimal_settings import PYTEST_ONLY_JWT_SECRET_KEY


@pytest.fixture
def _minimal_api_load_settings_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Tests that call ``create_app`` + ``get_session_factory()`` need ``load_settings()`` to succeed.

    Keeps values aligned with ``api.tests.minimal_settings.sample_api_settings`` defaults.
    """
    redis = "redis://127.0.0.1:6379/0"
    db = "postgresql+asyncpg://test:test@localhost:5432/fsdp_platform"
    monkeypatch.setenv("API_ENVIRONMENT", "test")
    monkeypatch.setenv("API_DATABASE_URL", db)
    monkeypatch.setenv("API_REDIS_URL", redis)
    monkeypatch.setenv("AUTH_JWT_SECRET_KEY", PYTEST_ONLY_JWT_SECRET_KEY)
    monkeypatch.setenv("MESSAGING_REDIS_URL", redis)
    monkeypatch.setenv("MESSAGING_EVENT_BUS_DSN", redis)
    reset_settings_cache()
    yield
    reset_settings_cache()
