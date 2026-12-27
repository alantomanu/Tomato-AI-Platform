"""Configuration validation utilities with fail-fast behavior."""

from __future__ import annotations

import logging
import sys
from typing import Callable


from py_config.base import BaseServiceConfig, ConfigError
from py_config.redaction import redact_dict

logger = logging.getLogger(__name__)


class ValidationResult:
    """Result of configuration validation."""

    def __init__(self, success: bool, errors: list[str] | None = None):
        """
        Initialize validation result.

        Args:
            success: Whether validation succeeded
            errors: List of validation errors (if any)
        """
        self.success = success
        self.errors = errors or []

    def __bool__(self) -> bool:
        """Return True if validation succeeded."""
        return self.success

    def __str__(self) -> str:
        """String representation of validation result."""
        if self.success:
            return "✅ Configuration validation passed"
        return "❌ Configuration validation failed:\n" + "\n".join(
            f"  - {error}" for error in self.errors
        )


def validate_required_secrets(
    config: BaseServiceConfig,
    required_secrets: list[str],
) -> ValidationResult:
    """
    Validate that required secrets are present and not placeholder values.

    Args:
        config: Configuration to validate
        required_secrets: List of required secret field names

    Returns:
        ValidationResult indicating success or failure
    """
    errors = []
    config_dict = config.model_dump()

    # Placeholder patterns that indicate secrets need to be set
    placeholder_patterns = [
        "INJECT_FROM_SECRET_MANAGER",
        "CHANGE_THIS",
        "CHANGE_IN_PRODUCTION",
        "TODO",
        "PLACEHOLDER",
        "EXAMPLE",
        "your-",
        "my-",
    ]

    for secret_name in required_secrets:
        # Handle nested fields (e.g., "auth.jwt_secret_key")
        parts = secret_name.split(".")
        value = config_dict
        field_found = True

        for part in parts:
            if isinstance(value, dict) and part in value:
                value = value[part]
            else:
                field_found = False
                break

        # Check if secret is missing
        if not field_found or value is None or value == "":
            errors.append(
                f"Required secret '{secret_name}' is missing or empty"
            )
            continue

        # Check if secret appears to be a placeholder
        if isinstance(value, str):
            value_upper = value.upper()
            for pattern in placeholder_patterns:
                if pattern.upper() in value_upper:
                    errors.append(
                        f"Secret '{secret_name}' appears to be a placeholder: '{value}'"
                    )
                    break

    return ValidationResult(success=len(errors) == 0, errors=errors)


def validate_environment_specific(
    config: BaseServiceConfig,
    validators: dict[str, Callable[[BaseServiceConfig], ValidationResult]],
) -> ValidationResult:
    """
    Run environment-specific validators.

    Args:
        config: Configuration to validate
        validators: Dict of environment -> validator function

    Returns:
        ValidationResult indicating success or failure
    """
    env = config.environment.lower()

    if env not in validators:
        logger.warning(f"No validators defined for environment '{env}'")
        return ValidationResult(success=True)

    validator = validators[env]
    return validator(config)


def validate_production_config(config: BaseServiceConfig) -> ValidationResult:
    """
    Validate production-specific configuration requirements.

    Args:
        config: Configuration to validate

    Returns:
        ValidationResult indicating success or failure
    """
    errors = []

    # Check SSL/TLS is enabled for production
    if hasattr(config, "database") and hasattr(config.database, "enable_ssl"):
        if not config.database.enable_ssl:
            errors.append("Database SSL must be enabled in production")

    # Check that debug/development features are disabled
    if hasattr(config, "enable_docs") and config.enable_docs:
        errors.append("API documentation should be disabled in production")

    if hasattr(config, "enable_profiling") and config.enable_profiling:
        errors.append("Profiling should be disabled in production")

    if hasattr(config, "logging"):
        if hasattr(config.logging, "level") and config.logging.level == "DEBUG":
            errors.append("Log level should not be DEBUG in production")

        if hasattr(config.logging, "enable_json") and not config.logging.enable_json:
            errors.append("JSON logging should be enabled in production")

    # Check CORS is properly configured
    if hasattr(config, "cors") and hasattr(config.cors, "allowed_origins"):
        if "*" in config.cors.allowed_origins or "http://localhost" in str(
            config.cors.allowed_origins
        ):
            errors.append(
                "CORS allowed_origins should not include '*' or localhost in production"
            )

    return ValidationResult(success=len(errors) == 0, errors=errors)


def validate_config_with_logging(
    config: BaseServiceConfig,
    additional_validators: list[Callable[[BaseServiceConfig], ValidationResult]]
    | None = None,
) -> ValidationResult:
    """
    Validate configuration with detailed logging.

    Args:
        config: Configuration to validate
        additional_validators: Additional validator functions to run

    Returns:
        ValidationResult indicating success or failure
    """
    logger.info(f"Validating configuration for {config.service_name}...")

    all_errors: list[str] = []

    # Basic validation (handled by Pydantic)
    try:
        config.validate_required_fields()
        logger.info("✅ Required fields validation passed")
    except ConfigError as e:
        all_errors.append(str(e))
        logger.error(f"❌ Required fields validation failed: {e}")

    # Environment-specific validation
    if config.is_production():
        result = validate_production_config(config)
        if not result:
            all_errors.extend(result.errors)
            logger.error("❌ Production configuration validation failed")
        else:
            logger.info("✅ Production configuration validation passed")

    # Run additional validators
    if additional_validators:
        for validator in additional_validators:
            result = validator(config)
            if not result:
                all_errors.extend(result.errors)
                logger.error(f"❌ Custom validator {validator.__name__} failed")
            else:
                logger.info(f"✅ Custom validator {validator.__name__} passed")

    # Log configuration (with secrets redacted)
    config_dict = config.model_dump()
    redacted_config = redact_dict(config_dict, redact_values=False)
    logger.info(f"Configuration summary: {redacted_config}")

    return ValidationResult(success=len(all_errors) == 0, errors=all_errors)


def fail_fast_on_invalid_config(
    config: BaseServiceConfig,
    additional_validators: list[Callable[[BaseServiceConfig], ValidationResult]]
    | None = None,
    exit_on_failure: bool = True,
) -> None:
    """
    Validate configuration and fail fast if invalid.

    This should be called at application startup to ensure fail-fast behavior.

    Args:
        config: Configuration to validate
        additional_validators: Additional validator functions to run
        exit_on_failure: If True, exit the process on validation failure

    Raises:
        ConfigError: If validation fails and exit_on_failure is False
    """
    result = validate_config_with_logging(config, additional_validators)

    if not result:
        error_message = (
            f"\n{'='*60}\n"
            f"❌ CONFIGURATION VALIDATION FAILED\n"
            f"{'='*60}\n"
            f"Service: {config.service_name}\n"
            f"Environment: {config.environment}\n"
            f"\nErrors:\n"
            + "\n".join(f"  {i+1}. {error}" for i, error in enumerate(result.errors))
            + f"\n{'='*60}\n"
            "Application cannot start with invalid configuration.\n"
            "Please fix the configuration errors and try again.\n"
            f"{'='*60}\n"
        )

        logger.critical(error_message)

        if exit_on_failure:
            sys.exit(1)
        else:
            raise ConfigError("\n".join(result.errors))

    logger.info(
        f"\n{'='*60}\n"
        f"✅ CONFIGURATION VALIDATION PASSED\n"
        f"{'='*60}\n"
        f"Service: {config.service_name}\n"
        f"Environment: {config.environment}\n"
        f"{'='*60}\n"
    )


def validate_config_on_startup(
    config: BaseServiceConfig,
    additional_validators: list[Callable[[BaseServiceConfig], ValidationResult]]
    | None = None,
) -> BaseServiceConfig:
    """
    Validate configuration on application startup.

    This is the main entry point for configuration validation.
    Call this at the start of your application's main function.

    Args:
        config: Configuration to validate
        additional_validators: Additional validator functions to run

    Returns:
        Validated configuration

    Raises:
        ConfigError: If validation fails (exits process by default)
    """
    fail_fast_on_invalid_config(config, additional_validators, exit_on_failure=True)
    return config
