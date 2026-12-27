"""
Centralized configuration management for Python services.

This package provides a robust configuration system following 12-Factor App principles.
"""

from py_config.base import (
    BaseServiceConfig,
    ConfigError,
    Environment,
)
from py_config.categories import (
    AuthSettings,
    CORSSettings,
    DatabaseSettings,
    EmailProvider,
    EmailSettings,
    FeatureFlagsSettings,
    LoggingSettings,
    LogLevel,
    MessagingSettings,
    ObservabilitySettings,
)
from py_config.loader import load_config, reset_config_cache, validate_config_on_startup
from py_config.redaction import (
    RedactingFormatter,
    redact_dict,
    redact_string,
    redact_url,
    safe_repr,
    should_redact_key,
)
from py_config.secrets import (
    SecretBackend,
    SecretError,
    SecretProvider,
    SecretsManager,
    get_secrets_manager,
    reset_secrets_manager,
)
from py_config.validation import (
    ValidationResult,
    fail_fast_on_invalid_config,
    validate_config_with_logging,
    validate_environment_specific,
    validate_production_config,
    validate_required_secrets,
)

# Alias for clarity
validate_config_on_startup_strict = fail_fast_on_invalid_config

__all__ = [
    "BaseServiceConfig",
    "ConfigError",
    "Environment",
    "AuthSettings",
    "CORSSettings",
    "DatabaseSettings",
    "EmailProvider",
    "EmailSettings",
    "FeatureFlagsSettings",
    "LoggingSettings",
    "LogLevel",
    "MessagingSettings",
    "ObservabilitySettings",
    "load_config",
    "reset_config_cache",
    "validate_config_on_startup",
    "SecretBackend",
    "SecretError",
    "SecretProvider",
    "SecretsManager",
    "get_secrets_manager",
    "reset_secrets_manager",
    "redact_dict",
    "redact_string",
    "redact_url",
    "safe_repr",
    "should_redact_key",
    "RedactingFormatter",
    "ValidationResult",
    "validate_config_with_logging",
    "validate_environment_specific",
    "validate_production_config",
    "validate_required_secrets",
    "fail_fast_on_invalid_config",
    "validate_config_on_startup_strict",
]

__version__ = "0.1.0"
