"""Minimal valid `BackendAPISettings` for unit tests (no real infra)."""

from __future__ import annotations

from py_config import AuthSettings, CORSSettings, MessagingSettings, ObservabilitySettings

from api.config.settings import ServiceSettings

# Opaque, non-mnemonic HMAC secret for pytest and `sample_api_settings` only.
# Never copy into real `.env` files or deployments.
PYTEST_ONLY_JWT_SECRET_KEY = (
    "b5e947c08c6d4122a3f891e0d7c2b9a184f63e520d1c4a8b7936f02518e0c7d09"
)


def sample_api_settings(**overrides: object) -> ServiceSettings:
    """Build settings that satisfy pydantic + `validate_required_fields`."""
    base: dict[str, object] = {
        "environment": "test",
        "database_url": "postgresql+asyncpg://test:test@localhost:5432/fsdp_platform",
        "redis_url": "redis://127.0.0.1:6379/0",
        "auth": AuthSettings(jwt_secret_key=PYTEST_ONLY_JWT_SECRET_KEY),
        "messaging": MessagingSettings(
            redis_url="redis://127.0.0.1:6379/0",
            event_bus_dsn="redis://127.0.0.1:6379/0",
        ),
        # Starlette TestClient uses Host `testserver`; CORS origins drive TrustedHostMiddleware.
        "cors": CORSSettings(
            allowed_origins=[
                "http://testserver",
                "http://localhost:3000",
                "http://localhost:3001",
            ],
        ),
        # Avoid live Redis/Postgres during FastAPI unit tests (observability /health probes).
        "observability": ObservabilitySettings(
            health_check_database=False,
            health_check_redis=False,
            tracing_enabled=False,
        ),
    }
    base.update(overrides)
    return ServiceSettings(**base)
