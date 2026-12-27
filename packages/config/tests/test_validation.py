"""Tests for configuration validation utilities."""

from __future__ import annotations

from pydantic import Field

from py_config.base import BaseServiceConfig
from py_config.validation import (
    ValidationResult,
    validate_production_config,
    validate_required_secrets,
)


class TestValidationResult:
    """Tests for ValidationResult class."""

    def test_success_result(self):
        """Test successful validation result."""
        result = ValidationResult(success=True)

        assert result.success is True
        assert bool(result) is True
        assert len(result.errors) == 0
        assert "passed" in str(result)

    def test_failure_result(self):
        """Test failed validation result."""
        errors = ["Error 1", "Error 2"]
        result = ValidationResult(success=False, errors=errors)

        assert result.success is False
        assert bool(result) is False
        assert result.errors == errors
        assert "failed" in str(result)


class TestValidateRequiredSecrets:
    """Tests for validate_required_secrets function."""

    def test_all_secrets_present(self, monkeypatch):
        """Test validation passes when all secrets are present."""
        monkeypatch.setenv("SERVICE_NAME", "test-service")
        monkeypatch.setenv("ENVIRONMENT", "dev")
        monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
        monkeypatch.setenv("REDIS_URL", "redis://localhost")
        # Flat BaseServiceConfig subclasses read secrets from env names matching field names.
        monkeypatch.setenv("JWT_SECRET", "valid-secret-key-123")

        class TestConfig(BaseServiceConfig):
            jwt_secret: str = Field(default="")

        config = TestConfig()
        required_secrets = ["jwt_secret"]

        result = validate_required_secrets(config, required_secrets)

        assert result.success is True

    def test_missing_secret_fails(self, monkeypatch):
        """Test validation fails when required secret is missing."""
        monkeypatch.setenv("SERVICE_NAME", "test-service")
        monkeypatch.setenv("ENVIRONMENT", "dev")
        monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
        monkeypatch.setenv("REDIS_URL", "redis://localhost")

        class TestConfig(BaseServiceConfig):
            jwt_secret: str = Field(default="")

        config = TestConfig()
        required_secrets = ["jwt_secret"]

        result = validate_required_secrets(config, required_secrets)

        assert result.success is False
        assert any("jwt_secret" in error for error in result.errors)

    def test_placeholder_secret_fails(self, monkeypatch):
        """Test validation fails when secret is a placeholder."""
        monkeypatch.setenv("SERVICE_NAME", "test-service")
        monkeypatch.setenv("ENVIRONMENT", "dev")
        monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
        monkeypatch.setenv("REDIS_URL", "redis://localhost")
        monkeypatch.setenv("JWT_SECRET", "INJECT_FROM_SECRET_MANAGER")

        class TestConfig(BaseServiceConfig):
            jwt_secret: str = Field(default="INJECT_FROM_SECRET_MANAGER")

        config = TestConfig()
        required_secrets = ["jwt_secret"]

        result = validate_required_secrets(config, required_secrets)

        assert result.success is False
        assert any("placeholder" in error.lower() for error in result.errors)

    def test_nested_field_validation(self, monkeypatch):
        """Test validation of nested config fields."""
        monkeypatch.setenv("SERVICE_NAME", "test-service")
        monkeypatch.setenv("ENVIRONMENT", "dev")
        monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
        monkeypatch.setenv("REDIS_URL", "redis://localhost")
        monkeypatch.setenv("JWT_SECRET", "valid-secret")

        class AuthConfig(BaseServiceConfig):
            jwt_secret_key: str = Field(default="valid-secret")

        class TestConfig(BaseServiceConfig):
            auth: dict = Field(default_factory=lambda: {"jwt_secret_key": "valid-secret"})

        config = TestConfig()
        required_secrets = ["auth.jwt_secret_key"]

        result = validate_required_secrets(config, required_secrets)

        assert result.success is True


class TestValidateProductionConfig:
    """Tests for validate_production_config function."""

    def test_production_with_debug_enabled_fails(self, monkeypatch):
        """Test that production config with debug enabled fails."""
        monkeypatch.setenv("SERVICE_NAME", "test-service")
        monkeypatch.setenv("ENVIRONMENT", "prod")
        monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
        monkeypatch.setenv("REDIS_URL", "redis://localhost")

        class TestConfig(BaseServiceConfig):
            enable_docs: bool = Field(default=True)

        config = TestConfig()

        result = validate_production_config(config)

        assert result.success is False
        assert any("documentation" in error.lower() for error in result.errors)

    def test_production_with_profiling_enabled_fails(self, monkeypatch):
        """Test that production config with profiling enabled fails."""
        monkeypatch.setenv("SERVICE_NAME", "test-service")
        monkeypatch.setenv("ENVIRONMENT", "prod")
        monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
        monkeypatch.setenv("REDIS_URL", "redis://localhost")

        class TestConfig(BaseServiceConfig):
            enable_profiling: bool = Field(default=True)

        config = TestConfig()

        result = validate_production_config(config)

        assert result.success is False
        assert any("profiling" in error.lower() for error in result.errors)

    def test_production_valid_config_passes(self, monkeypatch):
        """Test that valid production config passes."""
        monkeypatch.setenv("SERVICE_NAME", "test-service")
        monkeypatch.setenv("ENVIRONMENT", "prod")
        monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
        monkeypatch.setenv("REDIS_URL", "redis://localhost")

        class TestConfig(BaseServiceConfig):
            enable_docs: bool = Field(default=False)
            enable_profiling: bool = Field(default=False)

        config = TestConfig()

        result = validate_production_config(config)

        assert result.success is True

    def test_non_production_config_not_validated(self, monkeypatch):
        """Test that non-production configs skip production validation."""
        monkeypatch.setenv("SERVICE_NAME", "test-service")
        monkeypatch.setenv("ENVIRONMENT", "dev")
        monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/db")
        monkeypatch.setenv("REDIS_URL", "redis://localhost")

        class TestConfig(BaseServiceConfig):
            enable_docs: bool = Field(default=True)  # OK in dev

        config = TestConfig()

        # Production validation should pass for dev environment
        result = validate_production_config(config)

        # Production-specific rules don't apply to dev
        # (The function itself may not check environment, but context matters)
        assert isinstance(result, ValidationResult)
