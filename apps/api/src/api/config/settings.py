"""Backend API service configuration using centralized py-config."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from py_config import (
    AuthSettings,
    BaseServiceConfig,
    ConfigError,
    CORSSettings,
    EmailSettings,
    FeatureFlagsSettings,
    LoggingSettings,
    MessagingSettings,
    ObservabilitySettings,
)
from pydantic import Field, ValidationError
from pydantic_settings import SettingsConfigDict

# apps/api/.env — absolute path so startup works regardless of process cwd (pnpm, IDE tasks, etc.).
_API_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_API_ENV_FILE = _API_PROJECT_ROOT / ".env"


class BackendAPISettings(BaseServiceConfig):
    """
    Backend API service configuration.

    Extends BaseServiceConfig with service-specific settings.
    All configuration is loaded from environment variables following 12-Factor App principles.
    """

    model_config = SettingsConfigDict(
        env_prefix="API_",
        env_file=_API_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Service identification
    service_name: str = "backend-api"
    service_version: str = "0.1.0"
    api_prefix: str = "/api/v1"

    # Core infrastructure settings (categorized)
    auth: AuthSettings = Field(default_factory=AuthSettings)
    cors: CORSSettings = Field(default_factory=CORSSettings)
    email: EmailSettings = Field(default_factory=EmailSettings)
    features: FeatureFlagsSettings = Field(default_factory=FeatureFlagsSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    messaging: MessagingSettings = Field(default_factory=MessagingSettings)
    observability: ObservabilitySettings = Field(default_factory=ObservabilitySettings)

    # Database settings (from parent, but can override)
    # Inherited from BaseServiceConfig: database_url, redis_url
    database_enable_ssl: bool = Field(
        default=False,
        description=(
            "Require TLS for PostgreSQL (asyncpg sslmode); keep false for typical local Docker "
            "Postgres"
        ),
    )

    # Service-specific settings
    enable_docs: bool = Field(
        default=True, description="Enable OpenAPI documentation (dev/qa only)"
    )
    enable_profiling: bool = Field(
        default=False, description="Enable request profiling"
    )

    facial_embedding_match_threshold: float = Field(
        default=0.38,
        ge=0.2,
        le=0.95,
        description=(
            "Minimum cosine similarity between InsightFace templates for match "
            "(1:1 verify and 1:N face login)"
        ),
    )
    facial_liveness_challenge_ttl_seconds: int = Field(
        default=420,
        ge=120,
        le=3600,
        description="TTL for signed facial-login liveness challenge JWT (seconds)",
    )
    turnstile_secret_key: str = Field(
        default="",
        description="Cloudflare Turnstile secret; empty disables Turnstile checks",
    )
    turnstile_verify_magic_link: bool = Field(
        default=False,
        description=(
            "When true and turnstile_secret_key is set, magic-link request requires a valid token"
        ),
    )

    initial_application_client_id: str = Field(
        default="",
        description=(
            "With API_INITIAL_APPLICATION_CLIENT_SECRET, upserts one api_applications row at "
            "startup (bootstrap client credentials). Use the same id/secret in admin-web "
            "ADMIN_WEB_FSDP_CLIENT_* for the Next BFF."
        ),
    )
    initial_application_client_secret: str = Field(
        default="",
        description="Plaintext secret for the bootstrap application (hashed in the database).",
    )
    initial_application_display_name: str = Field(
        default="Bootstrap application",
        description="Display name for the env-synced bootstrap api_applications row.",
    )

    def should_enable_docs(self) -> bool:
        """Determine if API documentation should be enabled based on environment."""
        if not self.enable_docs:
            return False
        # Only enable docs in dev and qa environments
        return self.environment in ("dev", "qa", "test")

    def validate_email_config(self) -> None:
        """Validate email configuration based on provider."""
        if self.features.enable_email_notifications:
            self.email.validate_smtp_settings()
            self.email.validate_api_settings()


@lru_cache(maxsize=1)
def load_settings() -> BackendAPISettings:
    """
    Load and cache backend-api settings.

    This function loads configuration from environment variables, validates it,
    and caches the result for performance.

    Returns:
        BackendAPISettings: Validated configuration

    Raises:
        ConfigError: If configuration is invalid or missing required fields
    """
    try:
        settings = BackendAPISettings()

        # Log startup configuration (secrets redacted)
        settings.log_startup(include_secrets=False)

        # Validate required fields
        settings.validate_required_fields()

        # Service-specific validation
        if settings.features.enable_email_notifications:
            try:
                settings.validate_email_config()
            except ValueError as e:
                raise ConfigError(f"Email configuration validation failed: {e}") from e

        return settings

    except ValidationError as error:
        field_errors = []
        for err in error.errors():
            field_path = ".".join(str(loc) for loc in err["loc"])
            field_errors.append(f"{field_path}: {err['msg']}")

        error_message = (
            "Invalid backend-api configuration. Please check environment variables:\n"
            + "\n".join(f"  - {e}" for e in field_errors)
        )

        raise ConfigError(error_message) from error


def reset_settings_cache() -> None:
    """Clear cached settings for tests and one-off runtime processes."""
    load_settings.cache_clear()


def get_settings() -> BackendAPISettings:
    """
    Get backend-api settings (alias for load_settings).

    Use this function in FastAPI Depends() for dependency injection.

    Example:
        from api.config.settings import get_settings

        @app.get("/health")
        async def health(settings: BackendAPISettings = Depends(get_settings)):
            return {"status": "healthy", "environment": settings.environment}
    """
    return load_settings()


# Names expected by bootstrap, tests, and `api.config` package exports
ServiceSettings = BackendAPISettings
SettingsError = ConfigError
