"""Configuration categories for different service domains.

Nested ``BaseSettings`` groups (``AuthSettings``, ``MessagingSettings``, …) use
``env_file=None`` on purpose: they read only from ``os.environ``. Each service
entrypoint (``api.main``, ``worker.main``, …) must call ``load_dotenv`` for that
app's ``.env`` first. That avoids Windows / uvicorn-reload cases where the
process cwd is not ``apps/api`` (or ``apps/worker``), so a relative ``.env``
path would miss ``AUTH_*`` and other prefixed keys even though the app loaded
the correct file into the environment.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class LogLevel(str, Enum):
    """Supported log levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class DatabaseSettings(BaseSettings):
    """Database configuration (PostgreSQL with pgvector)."""

    model_config = SettingsConfigDict(
        env_prefix="DATABASE_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    url: str = Field(description="PostgreSQL connection URL")
    pool_size: int = Field(default=5, ge=1, le=100, description="Connection pool size")
    max_overflow: int = Field(
        default=10, ge=0, le=100, description="Max overflow connections"
    )
    pool_timeout: int = Field(default=30, ge=1, description="Pool timeout in seconds")
    pool_recycle: int = Field(
        default=3600, ge=0, description="Pool recycle time in seconds"
    )
    echo: bool = Field(default=False, description="Echo SQL queries (development only)")
    enable_ssl: bool = Field(default=False, description="Enable SSL connection")

    @field_validator("url")
    @classmethod
    def validate_postgres_url(cls, v: str) -> str:
        """Validate PostgreSQL URL format."""
        if not v.startswith(("postgresql://", "postgresql+asyncpg://")):
            raise ValueError(
                "database_url must start with postgresql:// or postgresql+asyncpg://"
            )
        return v


class MessagingSettings(BaseSettings):
    """Messaging and event bus configuration (Redis)."""

    model_config = SettingsConfigDict(
        env_prefix="MESSAGING_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    redis_url: str = Field(description="Redis connection URL")
    event_bus_dsn: str = Field(description="Event bus DSN (can be same as redis_url)")

    # Outbox pattern configuration
    enable_outbox: bool = Field(default=True, description="Enable outbox pattern")
    outbox_poll_interval_seconds: float = Field(
        default=2.0, gt=0.0, description="Outbox polling interval"
    )
    outbox_batch_size: int = Field(
        default=100, ge=1, le=1000, description="Outbox batch size"
    )
    outbox_max_retries: int = Field(default=5, ge=1, description="Max outbox retries")
    outbox_initial_retry_delay_seconds: float = Field(
        default=1.0, gt=0.0, description="Initial retry delay"
    )
    outbox_max_retry_delay_seconds: float = Field(
        default=300.0, gt=0.0, description="Max retry delay"
    )
    outbox_retry_backoff_multiplier: float = Field(
        default=2.0, gt=1.0, description="Retry backoff multiplier"
    )

    @field_validator("redis_url", "event_bus_dsn")
    @classmethod
    def validate_redis_url(cls, v: str) -> str:
        """Validate Redis URL format."""
        if not v.startswith("redis://") and not v.startswith("rediss://"):
            raise ValueError("Redis URL must start with redis:// or rediss://")
        return v


class AuthSettings(BaseSettings):
    """Authentication and authorization configuration."""

    model_config = SettingsConfigDict(
        env_prefix="AUTH_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    # JWT settings
    jwt_secret_key: str = Field(description="JWT secret key")
    jwt_algorithm: str = Field(default="HS256", description="JWT algorithm")
    jwt_access_token_expire_minutes: int = Field(
        default=60 * 24, ge=1, description="Access token expiry (minutes)"
    )
    jwt_refresh_token_expire_days: int = Field(
        default=30, ge=1, description="Refresh token expiry (days)"
    )

    # Session settings
    session_expiry_hours: int = Field(default=24, ge=1, description="Session expiry (hours)")

    # Magic link settings
    magic_link_expiry_minutes: int = Field(
        default=15, ge=1, le=60, description="Magic link expiry (minutes)"
    )
    magic_link_base_url: str = Field(
        default="http://localhost:3000/auth/verify",
        description="Base URL for magic link verification",
    )

    # Invite-only onboarding settings
    enable_invite_only: bool = Field(
        default=True,
        description="Enable invite-only onboarding (no public signup)",
    )
    invitation_expiry_days: int = Field(
        default=7,
        ge=1,
        le=30,
        description="Default invitation expiry (days)",
    )
    invitation_accept_base_url: str = Field(
        default="http://localhost:3001/auth/accept-invitation",
        description=(
            "Client-web accept-invitation page for platform_user-only invites; append ?token=… "
            "(AUTH_INVITATION_ACCEPT_BASE_URL)."
        ),
    )
    admin_invitation_accept_base_url: str = Field(
        default="http://localhost:3000/auth/accept-invitation",
        description=(
            "Admin-web accept-invitation page when the invite includes admin or super_admin; "
            "append ?token=… (AUTH_ADMIN_INVITATION_ACCEPT_BASE_URL)."
        ),
    )

    # Super admin bootstrap (only when the ``users`` table is empty)
    super_admin_email: str | None = Field(
        default=None,
        description=(
            "Email for the first super-admin row created on an empty database "
            "(AUTH_SUPER_ADMIN_EMAIL). Ignored for authorization once users exist."
        ),
    )
    super_admin_name: str | None = Field(
        default=None,
        description=(
            "Optional public display name (AUTH_SUPER_ADMIN_NAME) when a user has "
            "the super_admin platform role in the database."
        ),
    )
    enable_super_admin_bootstrap: bool = Field(
        default=False,
        description=(
            "When true, create the initial super admin from AUTH_SUPER_ADMIN_* if "
            "the user table has zero rows."
        ),
    )

    # Facial authentication settings
    enable_facial_authentication: bool = Field(
        default=True,
        description="Enable facial authentication for assessments",
    )
    facial_verification_confidence_threshold: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Minimum confidence score for facial verification",
    )
    facial_verification_liveness_threshold: float = Field(
        default=0.80,
        ge=0.0,
        le=1.0,
        description="Minimum liveness score for facial verification",
    )
    facial_verification_quality_threshold: float = Field(
        default=0.70,
        ge=0.0,
        le=1.0,
        description="Minimum image quality score for facial verification",
    )
    facial_enrollment_quality_threshold: float = Field(
        default=0.75,
        ge=0.0,
        le=1.0,
        description="Minimum quality score for facial enrollment",
    )
    max_failed_verifications_before_suspension: int = Field(
        default=5,
        ge=1,
        description="Max failed verifications before profile suspension",
    )

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_jwt_algorithm(cls, v: str) -> str:
        """Validate JWT algorithm."""
        allowed = ["HS256", "HS384", "HS512", "RS256", "RS384", "RS512"]
        if v not in allowed:
            raise ValueError(f"jwt_algorithm must be one of: {', '.join(allowed)}")
        return v

    @field_validator("super_admin_email")
    @classmethod
    def validate_super_admin_email(cls, v: str | None) -> str | None:
        """Validate super admin email format."""
        if v and "@" not in v:
            raise ValueError("super_admin_email must be a valid email address")
        return v

    def validate_super_admin_config(self, environment: str) -> None:
        """Validate super admin configuration based on environment."""
        if environment == "prod" and self.enable_super_admin_bootstrap:
            if not self.super_admin_email:
                raise ValueError(
                    "super_admin_email is required in production when "
                    "enable_super_admin_bootstrap is True"
                )


class EmailProvider(str, Enum):
    """Supported email providers."""

    SMTP = "smtp"
    SENDGRID = "sendgrid"
    SES = "ses"
    MAILGUN = "mailgun"
    RESEND = "resend"


class EmailSettings(BaseSettings):
    """Email provider configuration."""

    model_config = SettingsConfigDict(
        env_prefix="EMAIL_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    provider: EmailProvider = Field(default=EmailProvider.SMTP, description="Email provider")
    from_email: str = Field(
        default="noreply@platform.example.com", description="Default from email"
    )
    from_name: str = Field(
        default="Tomato AI Platform", description="Default from name"
    )

    # SMTP settings
    smtp_host: str | None = Field(default=None, description="SMTP server host")
    smtp_port: int = Field(default=587, ge=1, le=65535, description="SMTP server port")
    smtp_username: str | None = Field(default=None, description="SMTP username")
    smtp_password: str | None = Field(default=None, description="SMTP password")
    smtp_use_tls: bool = Field(default=True, description="Use TLS for SMTP")

    @field_validator("smtp_port", mode="before")
    @classmethod
    def _coerce_blank_smtp_port(cls, value: object) -> object:
        """`.env` often sets `EMAIL_SMTP_PORT=` when SMTP is unused; treat as missing."""
        if isinstance(value, str) and value.strip() == "":
            return cls.model_fields["smtp_port"].default
        return value

    @field_validator("smtp_use_tls", mode="before")
    @classmethod
    def _coerce_blank_smtp_use_tls(cls, value: object) -> object:
        """Treat `EMAIL_SMTP_USE_TLS=` as unset so defaults apply."""
        if isinstance(value, str) and value.strip() == "":
            return cls.model_fields["smtp_use_tls"].default
        return value

    # API-based providers (SendGrid, SES, Mailgun, Resend)
    api_key: str | None = Field(default=None, description="API key for email provider")
    api_region: str | None = Field(default=None, description="API region (for SES)")

    def validate_smtp_settings(self) -> None:
        """Validate SMTP settings if SMTP provider is used."""
        if self.provider == EmailProvider.SMTP:
            if not self.smtp_host:
                raise ValueError("smtp_host is required when using SMTP provider")
            if not self.smtp_username:
                raise ValueError("smtp_username is required when using SMTP provider")
            if not self.smtp_password:
                raise ValueError("smtp_password is required when using SMTP provider")

    def validate_api_settings(self) -> None:
        """Validate API settings for API-based providers."""
        if self.provider in [
            EmailProvider.SENDGRID,
            EmailProvider.MAILGUN,
            EmailProvider.RESEND,
        ]:
            if not self.api_key:
                raise ValueError(f"api_key is required when using {self.provider} provider")
        elif self.provider == EmailProvider.SES:
            if not self.api_key or not self.api_region:
                raise ValueError("api_key and api_region are required when using SES provider")


class ObservabilitySettings(BaseSettings):
    """Observability and monitoring configuration."""

    model_config = SettingsConfigDict(
        env_prefix="OBSERVABILITY_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    # Metrics
    metrics_enabled: bool = Field(default=True, description="Enable metrics collection")
    metrics_port: int = Field(
        default=9090, ge=1024, le=65535, description="Prometheus metrics port"
    )

    # Tracing
    tracing_enabled: bool = Field(default=True, description="Enable distributed tracing")
    tracing_sample_rate: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Tracing sample rate (0.0 to 1.0)"
    )
    tracing_exporter: Literal["console", "otlp"] = Field(
        default="console",
        description="Span exporter: console (dev) or otlp (HTTP collector)",
    )
    tracing_endpoint: str | None = Field(
        default=None,
        description="OTLP HTTP traces URL, e.g. http://otel-collector:4318/v1/traces",
    )

    # Health checks
    health_check_enabled: bool = Field(default=True, description="Enable health checks")
    health_check_database: bool = Field(
        default=True, description="Include database in health checks"
    )
    health_check_redis: bool = Field(
        default=True, description="Include Redis in health checks"
    )
    health_check_timeout_seconds: float = Field(
        default=5.0, gt=0.0, description="Health check timeout"
    )


class FeatureFlagsSettings(BaseSettings):
    """Feature flags configuration (only keys read by services today)."""

    model_config = SettingsConfigDict(
        env_prefix="FEATURE_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    enable_email_notifications: bool = Field(
        default=False,
        description=(
            "Enable outbound email (magic links, notifications). When true, configure "
            "EMAIL_* for the active provider (see apps/api/.env.example). Default false "
            "for local dev without SMTP."
        ),
    )


class LoggingSettings(BaseSettings):
    """Logging configuration."""

    model_config = SettingsConfigDict(
        env_prefix="LOG_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    level: LogLevel = Field(default=LogLevel.INFO, description="Log level")
    format: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        description="Log format",
    )
    enable_json: bool = Field(
        default=False, description="Enable JSON logging (for production)"
    )
    enable_correlation_id: bool = Field(
        default=True, description="Enable correlation ID tracking"
    )
    enable_trace_id: bool = Field(default=True, description="Enable trace ID tracking")
    filter_sensitive_data: bool = Field(
        default=True, description="Filter sensitive data from logs"
    )

    # Sensitive keys to filter
    sensitive_keys: list[str] = Field(
        default_factory=lambda: [
            "password",
            "secret",
            "token",
            "api_key",
            "private_key",
            "jwt",
            "authorization",
            "auth",
            "credential",
        ],
        description="Keys to redact from logs",
    )

    # File logging (optional)
    enable_file_logging: bool = Field(default=False, description="Enable file logging")
    file_path: str | None = Field(default=None, description="Log file path")
    max_bytes: int = Field(
        default=10_000_000, ge=1000, description="Max log file size in bytes"
    )
    backup_count: int = Field(default=5, ge=0, description="Number of backup log files")


class CORSSettings(BaseSettings):
    """CORS configuration for API services."""

    model_config = SettingsConfigDict(
        env_prefix="CORS_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:3001",
        ],
        description="Allowed CORS origins",
    )
    allowed_methods: list[str] = Field(
        default_factory=lambda: ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        description="Allowed HTTP methods",
    )
    allowed_headers: list[str] = Field(
        default_factory=lambda: ["*"], description="Allowed headers"
    )
    allow_credentials: bool = Field(default=True, description="Allow credentials")
    max_age: int = Field(default=3600, ge=0, description="Preflight cache time (seconds)")
