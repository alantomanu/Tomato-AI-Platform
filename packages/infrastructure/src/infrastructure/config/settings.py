"""
Infrastructure settings using centralized py-config.

Configuration for external services and adapters.
Integrates with py-config for consistent configuration management.
"""

from __future__ import annotations

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AIServiceSettings(BaseSettings):
    """
    AI service configuration.

    Uses **API_** prefixed variables so infrastructure AI config matches Backend API conventions
    (e.g. ``API_OPENAI_API_KEY``).

    Each key field accepts the canonical ``API_*`` name first, then the deprecated ``AI_*`` alias.
    """

    provider: str = Field(
        default="none",
        description="AI provider: none (no LLM; local auth-only), openai, gemini",
    )
    openai_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("API_OPENAI_API_KEY", "AI_OPENAI_API_KEY"),
        description="OpenAI API key (SECRET)",
    )
    openai_model: str = Field(
        default="gpt-4o",
        validation_alias=AliasChoices("API_OPENAI_MODEL", "AI_OPENAI_MODEL"),
        description="Default OpenAI model (Chat Completions); use a model your key can access.",
    )
    gemini_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("API_GEMINI_API_KEY", "AI_GEMINI_API_KEY"),
        description="Google Gemini API key (SECRET)",
    )
    gemini_model: str = Field(
        default="gemini-pro",
        validation_alias=AliasChoices("API_GEMINI_MODEL", "AI_GEMINI_MODEL"),
        description="Default Gemini model",
    )
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Default temperature")
    max_tokens: int | None = Field(default=None, ge=1, description="Maximum tokens")
    enable_guardrails: bool = Field(default=True, description="Enable input/output guardrails")
    enable_usage_tracking: bool = Field(default=True, description="Enable usage tracking")
    enable_cost_tracking: bool = Field(default=True, description="Enable cost tracking")

    model_config = SettingsConfigDict(
        env_prefix="API_",
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        """Validate AI provider."""
        allowed = ["none", "openai", "gemini", "anthropic"]
        if v.lower() not in allowed:
            raise ValueError(f"provider must be one of: {', '.join(allowed)}")
        return v.lower()

    def validate_api_keys(self) -> None:
        """Validate that required API keys are present."""
        if self.provider == "none":
            return
        if self.provider == "openai" and not self.openai_api_key:
            raise ValueError(
                "openai_api_key is required when using OpenAI provider "
                "(set API_OPENAI_API_KEY, or deprecated AI_OPENAI_API_KEY)"
            )
        if self.provider == "gemini" and not self.gemini_api_key:
            raise ValueError(
                "gemini_api_key is required when using Gemini provider "
                "(set API_GEMINI_API_KEY, or deprecated AI_GEMINI_API_KEY)"
            )


class EventingSettings(BaseSettings):
    """
    Eventing configuration.

    Manages event bus, outbox pattern, and event store configuration.
    """

    redis_url: str = Field(
        default="redis://localhost:6379",
        description="Redis connection URL",
    )
    enable_outbox: bool = Field(default=True, description="Enable outbox pattern")
    outbox_batch_size: int = Field(default=100, ge=1, le=1000, description="Outbox batch size")
    event_store_enabled: bool = Field(default=True, description="Enable event store")

    model_config = SettingsConfigDict(
        env_prefix="EVENTING_",
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, v: str) -> str:
        """Validate Redis URL format."""
        if not v.startswith(("redis://", "rediss://")):
            raise ValueError("redis_url must start with redis:// or rediss://")
        return v


class FileStorageSettings(BaseSettings):
    """
    File storage configuration.

    Supports local filesystem and cloud storage (S3, etc.).
    AWS credentials should be loaded from secret manager in production.
    """

    provider: str = Field(default="local", description="Storage provider (local, s3)")
    local_path: str = Field(default="./storage", description="Local storage path")
    local_base_url: str = Field(
        default="http://localhost:8000/files",
        description="Base URL for local files",
    )
    s3_bucket: str | None = Field(default=None, description="S3 bucket name")
    s3_region: str = Field(default="us-east-1", description="S3 region")
    aws_access_key_id: str | None = Field(default=None, description="AWS access key (SECRET)")
    aws_secret_access_key: str | None = Field(
        default=None, description="AWS secret key (SECRET)"
    )

    model_config = SettingsConfigDict(
        env_prefix="FILE_STORAGE_",
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        """Validate storage provider."""
        allowed = ["local", "s3", "gcs", "azure"]
        if v.lower() not in allowed:
            raise ValueError(f"provider must be one of: {', '.join(allowed)}")
        return v.lower()

    def validate_s3_settings(self) -> None:
        """Validate S3 settings if S3 provider is used."""
        if self.provider == "s3":
            if not self.s3_bucket:
                raise ValueError("s3_bucket is required when using S3 provider")
            if not self.aws_access_key_id or not self.aws_secret_access_key:
                raise ValueError(
                    "aws_access_key_id and aws_secret_access_key are required for S3"
                )


class DatabaseSettings(BaseSettings):
    """
    Database configuration.

    Note: This is a simplified version. For production, use py-config's DatabaseSettings
    which includes advanced features like SSL, connection pooling, etc.
    """

    url: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/fsdp_platform",
        description="Database connection URL (contains credentials - SECRET)",
    )
    pool_size: int = Field(default=5, ge=1, le=100, description="Connection pool size")
    max_overflow: int = Field(default=10, ge=0, le=100, description="Maximum overflow connections")
    echo: bool = Field(default=False, description="Echo SQL queries (development only)")

    model_config = SettingsConfigDict(
        env_prefix="DATABASE_",
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Validate database URL format."""
        if not v.startswith(("postgresql://", "postgresql+asyncpg://")):
            raise ValueError("url must start with postgresql:// or postgresql+asyncpg://")
        return v


class InfrastructureSettings(BaseSettings):
    """
    Infrastructure layer settings.

    Aggregates configuration for all infrastructure components.
    This provides a unified configuration interface for the infrastructure layer.

    Note: For production services, prefer using py-config's BaseServiceConfig
    which provides additional validation, secrets management, and observability.
    """

    ai_service: AIServiceSettings = Field(default_factory=AIServiceSettings)
    eventing: EventingSettings = Field(default_factory=EventingSettings)
    file_storage: FileStorageSettings = Field(default_factory=FileStorageSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    @classmethod
    def load(cls) -> InfrastructureSettings:
        """
        Load settings from environment.

        Returns:
            InfrastructureSettings: Loaded configuration
        """
        return cls(
            ai_service=AIServiceSettings(),
            eventing=EventingSettings(),
            file_storage=FileStorageSettings(),
            database=DatabaseSettings(),
        )

    def validate_all(self) -> None:
        """
        Validate all infrastructure settings.

        Raises:
            ValueError: If any validation fails
        """
        self.ai_service.validate_api_keys()

        # Validate file storage if using S3
        if self.file_storage.provider == "s3":
            self.file_storage.validate_s3_settings()
