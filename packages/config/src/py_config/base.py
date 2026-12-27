"""Base configuration classes and utilities."""

from __future__ import annotations

import logging
from enum import Enum
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from py_config.database_url import to_asyncpg_database_url

logger = logging.getLogger(__name__)


class ConfigError(RuntimeError):
    """Raised when configuration is invalid or missing."""


class Environment(str, Enum):
    """Supported environment types."""

    DEV = "dev"
    QA = "qa"
    STAGING = "staging"
    PROD = "prod"
    TEST = "test"

    @classmethod
    def from_string(cls, value: str) -> Environment:
        """Parse environment from string."""
        try:
            return cls(value.lower())
        except ValueError:
            valid = ", ".join([e.value for e in cls])
            raise ConfigError(
                f"Invalid environment '{value}'. Must be one of: {valid}"
            ) from None


class BaseServiceConfig(BaseSettings):
    """
    Base configuration for all services.

    All service configurations should inherit from this class.
    Provides common settings required by all services.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Service identification
    service_name: str = Field(description="Name of the service")
    service_version: str = Field(default="0.1.0", description="Service version")
    environment: str = Field(description="Environment (dev, qa, staging, prod)")

    # Core infrastructure (required for fail-fast)
    database_url: str = Field(description="PostgreSQL connection URL")
    redis_url: str = Field(description="Redis connection URL")

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        """Validate environment value."""
        normalized = v.lower().strip()
        aliases = {
            "development": Environment.DEV.value,
            "production": Environment.PROD.value,
        }
        canonical = aliases.get(normalized, normalized)
        Environment.from_string(canonical)
        return canonical

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        """Accept hosted Postgres URLs and force the asyncpg SQLAlchemy driver."""
        return to_asyncpg_database_url(v)

    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == Environment.PROD.value

    def is_development(self) -> bool:
        """Check if running in development or automated test environment."""
        return self.environment in (
            Environment.DEV.value,
            Environment.TEST.value,
        )

    def get_environment(self) -> Environment:
        """Get environment as enum."""
        return Environment.from_string(self.environment)

    def log_startup(self, *, include_secrets: bool = False) -> None:
        """
        Log configuration at startup.

        By default, secrets are redacted for security.
        Set include_secrets=True only in development.
        """
        logger.info(f"Loading configuration for {self.service_name} v{self.service_version}")
        logger.info(f"Environment: {self.environment}")

        # Log configuration (redact secrets)
        config_dict = self.model_dump()
        sensitive_keys = {
            "secret",
            "password",
            "token",
            "key",
            "api_key",
            "private_key",
            "jwt_secret",
        }

        for key, value in config_dict.items():
            if not include_secrets and any(
                sensitive in key.lower() for sensitive in sensitive_keys
            ):
                logger.info(f"  {key}: [REDACTED]")
            elif isinstance(value, dict):
                logger.info(f"  {key}: <nested config>")
            elif isinstance(value, list):
                logger.info(f"  {key}: <list with {len(value)} items>")
            else:
                logger.info(f"  {key}: {value}")

    def validate_required_fields(self) -> None:
        """
        Validate that all required fields are present and valid.

        Called automatically by Pydantic, but can be called explicitly
        for additional validation logic.
        """
        if not self.service_name:
            raise ConfigError("service_name is required")
        if not self.environment:
            raise ConfigError("environment is required")
        if not self.database_url:
            raise ConfigError("database_url is required")
        if not self.redis_url:
            raise ConfigError("redis_url is required")


class SettingsMixin:
    """
    Mixin for settings classes that provides common utility methods.

    Use this for settings categories that need helper methods.
    """

    def to_dict(self) -> dict[str, Any]:
        """Convert settings to dictionary."""
        if hasattr(self, "model_dump"):
            return self.model_dump()  # type: ignore
        return {}

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value by key."""
        return getattr(self, key, default)
