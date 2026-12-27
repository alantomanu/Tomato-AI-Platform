"""Configuration loader with caching and validation."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import TypeVar

from pydantic import ValidationError

from py_config.base import BaseServiceConfig, ConfigError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseServiceConfig)


@lru_cache(maxsize=1)
def load_config(config_class: type[T] = BaseServiceConfig) -> T:  # type: ignore
    """
    Load and cache configuration.

    This function loads configuration from environment variables and validates it.
    The configuration is cached for performance.

    Args:
        config_class: Configuration class to load (defaults to BaseServiceConfig)

    Returns:
        Loaded and validated configuration instance

    Raises:
        ConfigError: If configuration is invalid or missing required fields

    Example:
        >>> config = load_config()
        >>> print(config.environment)
        'dev'

        >>> from my_service.config import MyServiceConfig
        >>> config = load_config(MyServiceConfig)
        >>> print(config.my_custom_setting)
    """
    try:
        config = config_class()

        # Log startup configuration (secrets redacted)
        if hasattr(config, "log_startup"):
            config.log_startup(include_secrets=False)

        # Validate required fields
        if hasattr(config, "validate_required_fields"):
            config.validate_required_fields()

        logger.info(f"Configuration loaded successfully for {config.service_name}")
        return config

    except ValidationError as error:
        # Extract field errors for better error messages
        field_errors = []
        for err in error.errors():
            field_path = ".".join(str(loc) for loc in err["loc"])
            field_errors.append(f"{field_path}: {err['msg']}")

        error_message = (
            "Invalid configuration. Please check environment variables:\n"
            + "\n".join(f"  - {e}" for e in field_errors)
        )

        logger.error(error_message)
        raise ConfigError(error_message) from error

    except Exception as error:
        logger.error(f"Unexpected error loading configuration: {error}")
        raise ConfigError(f"Failed to load configuration: {error}") from error


def reset_config_cache() -> None:
    """
    Clear cached configuration.

    Use this in tests or when configuration needs to be reloaded.

    Example:
        >>> reset_config_cache()
        >>> config = load_config()  # Reloads from environment
    """
    load_config.cache_clear()
    logger.debug("Configuration cache cleared")


def validate_config_on_startup(config_class: type[T] = BaseServiceConfig) -> T:  # type: ignore
    """
    Validate configuration on application startup.

    This function should be called at the entry point of your application
    to ensure fail-fast behavior if configuration is invalid.

    Args:
        config_class: Configuration class to validate

    Returns:
        Validated configuration instance

    Raises:
        ConfigError: If configuration is invalid, causing application to fail fast

    Example:
        >>> # In main.py or app.py
        >>> from py_config import validate_config_on_startup
        >>> from my_service.config import MyServiceConfig
        >>>
        >>> config = validate_config_on_startup(MyServiceConfig)
        >>> # Application continues only if config is valid
    """
    logger.info("Validating configuration on startup...")

    try:
        config = load_config(config_class)
        logger.info("✅ Configuration validation passed")
        return config

    except ConfigError as error:
        logger.critical(f"❌ Configuration validation failed: {error}")
        logger.critical("Application cannot start with invalid configuration")
        raise
