"""Background jobs service configuration using centralized py-config."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from py_config import (
    BaseServiceConfig,
    ConfigError,
    EmailSettings,
    FeatureFlagsSettings,
    LoggingSettings,
    MessagingSettings,
    ObservabilitySettings,
)
from pydantic import Field, ValidationError
from pydantic_settings import SettingsConfigDict

# apps/worker/.env — absolute path so startup works regardless of process cwd.
_WORKER_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_WORKER_ENV_FILE = _WORKER_PROJECT_ROOT / ".env"


class BackgroundJobsSettings(BaseServiceConfig):
    """
    Background jobs service configuration.

    Extends BaseServiceConfig with worker-specific settings.
    All configuration is loaded from environment variables following 12-Factor App principles.
    """

    model_config = SettingsConfigDict(
        env_prefix="WORKER_",
        env_file=_WORKER_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Service identification
    service_name: str = "background-jobs"
    service_version: str = "0.1.0"

    # Core infrastructure settings (categorized)
    features: FeatureFlagsSettings = Field(default_factory=FeatureFlagsSettings)
    email: EmailSettings = Field(default_factory=EmailSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    messaging: MessagingSettings = Field(default_factory=MessagingSettings)
    observability: ObservabilitySettings = Field(default_factory=ObservabilitySettings)

    # Worker-specific settings
    database_enable_ssl: bool = Field(
        default=False,
        description="Require TLS for PostgreSQL. Keep false for local Docker Postgres.",
    )
    worker_concurrency: int = Field(
        default=1, ge=1, le=10, description="Worker concurrency"
    )
    worker_prefetch_multiplier: int = Field(
        default=4, ge=1, description="Prefetch multiplier"
    )
    task_time_limit: int = Field(
        default=3600, ge=60, description="Task time limit in seconds"
    )
    task_soft_time_limit: int = Field(
        default=3000, ge=60, description="Task soft time limit in seconds"
    )

    # Outbox dispatcher configuration (from messaging settings)
    # Inherited via messaging.outbox_* fields

    def get_celery_config(self) -> dict:
        """
        Get Celery configuration dictionary.

        Returns configuration suitable for Celery app.config_from_object()
        """
        return {
            "broker_url": self.messaging.redis_url,
            "result_backend": self.messaging.redis_url,
            "task_serializer": "json",
            "result_serializer": "json",
            "accept_content": ["json"],
            "timezone": "UTC",
            "enable_utc": True,
            "worker_prefetch_multiplier": self.worker_prefetch_multiplier,
            "task_time_limit": self.task_time_limit,
            "task_soft_time_limit": self.task_soft_time_limit,
            "worker_max_tasks_per_child": 1000,
            "worker_disable_rate_limits": False,
            "task_acks_late": True,
            "task_reject_on_worker_lost": True,
        }


@lru_cache(maxsize=1)
def load_settings() -> BackgroundJobsSettings:
    """
    Load and cache background-jobs settings.

    This function loads configuration from environment variables, validates it,
    and caches the result for performance.

    Returns:
        BackgroundJobsSettings: Validated configuration

    Raises:
        ConfigError: If configuration is invalid or missing required fields
    """
    try:
        settings = BackgroundJobsSettings()

        # Log startup configuration (secrets redacted)
        settings.log_startup(include_secrets=False)

        # Validate required fields
        settings.validate_required_fields()

        return settings

    except ValidationError as error:
        field_errors = []
        for err in error.errors():
            field_path = ".".join(str(loc) for loc in err["loc"])
            field_errors.append(f"{field_path}: {err['msg']}")

        error_message = (
            "Invalid background-jobs configuration. Please check environment variables:\n"
            + "\n".join(f"  - {e}" for e in field_errors)
        )

        raise ConfigError(error_message) from error


def reset_settings_cache() -> None:
    """Clear cached settings for tests and one-off runtime processes."""
    load_settings.cache_clear()


def get_settings() -> BackgroundJobsSettings:
    """
    Get background-jobs settings (alias for load_settings).

    Use this function to get settings in worker tasks.

    Example:
        from worker.config.settings import get_settings

        @celery_app.task
        def my_task():
            settings = get_settings()
            logger.info(f"Running in {settings.environment} environment")
    """
    return load_settings()


ServiceSettings = BackgroundJobsSettings
SettingsError = ConfigError
