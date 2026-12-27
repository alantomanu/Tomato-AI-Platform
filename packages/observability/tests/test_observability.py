"""Tests for observability system."""

import json
from io import StringIO

import pytest

from observability import LogContext, get_logger, setup_logging
from observability.config import LogFormat, LogLevel, ObservabilitySettings
from observability.context import (
    clear_context,
    generate_correlation_id,
    get_all_context,
    get_correlation_id,
    set_correlation_id,
)
from observability.filters import SensitiveDataFilter


class TestStructuredLogging:
    """Test structured logging functionality."""

    def setup_method(self):
        """Setup for each test."""
        clear_context()

    def test_json_logging_format(self):
        """Test that logs are formatted as JSON."""
        # Setup
        log_stream = StringIO()

        settings = ObservabilitySettings(
            service_name="test-service",
            service_version="1.0.0",
            environment="test",
            log_level=LogLevel.INFO,
            log_format=LogFormat.JSON,
        )
        setup_logging(settings)

        # Add handler to capture output
        logger = get_logger("test_logger")
        logger.handlers[0].stream = log_stream

        # Test
        logger.info("Test message", extra={"action": "test"})

        # Validate
        log_output = log_stream.getvalue().strip()
        log_entry = json.loads(log_output)

        assert log_entry["service_name"] == "test-service"
        assert log_entry["service_version"] == "1.0.0"
        assert log_entry["environment"] == "test"
        assert log_entry["level"] == "INFO"
        assert log_entry["message"] == "Test message"
        assert log_entry["action"] == "test"
        assert "timestamp" in log_entry

    def test_correlation_id_in_logs(self):
        """Test that correlation_id appears in logs."""
        # Setup
        log_stream = StringIO()
        settings = ObservabilitySettings(
            service_name="test-service",
            log_format=LogFormat.JSON,
        )
        setup_logging(settings)

        logger = get_logger("test_logger")
        logger.handlers[0].stream = log_stream

        # Test with context
        correlation_id = "test-correlation-123"
        with LogContext(correlation_id=correlation_id):
            logger.info("Test with correlation")

        # Validate
        log_output = log_stream.getvalue().strip()
        log_entry = json.loads(log_output)
        assert log_entry["correlation_id"] == correlation_id

    def test_sensitive_data_filtering(self):
        """Test that sensitive data is redacted."""
        # Setup
        log_stream = StringIO()
        settings = ObservabilitySettings(
            service_name="test-service",
            log_format=LogFormat.JSON,
            log_filter_sensitive_data=True,
        )
        setup_logging(settings)

        logger = get_logger("test_logger")
        logger.handlers[0].stream = log_stream

        # Test
        logger.info(
            "User login",
            extra={
                "user_id": "user123",
                "password": "secret123",
                "api_key": "key456",
            },
        )

        # Validate
        log_output = log_stream.getvalue().strip()
        log_entry = json.loads(log_output)
        assert log_entry["user_id"] == "user123"
        assert log_entry["password"] == "[REDACTED]"
        assert log_entry["api_key"] == "[REDACTED]"


class TestCorrelationID:
    """Test correlation ID functionality."""

    def setup_method(self):
        """Setup for each test."""
        clear_context()

    def test_correlation_id_generation(self):
        """Test correlation ID generation."""
        correlation_id = generate_correlation_id()
        assert correlation_id is not None
        assert len(correlation_id) > 0

    def test_correlation_id_context(self):
        """Test correlation ID context management."""
        correlation_id = "test-123"
        set_correlation_id(correlation_id)

        assert get_correlation_id() == correlation_id

        clear_context()
        assert get_correlation_id() is None

    def test_correlation_id_context_manager(self):
        """Test LogContext context manager."""
        correlation_id = "test-456"

        with LogContext(correlation_id=correlation_id, user_id="user789"):
            assert get_correlation_id() == correlation_id
            context = get_all_context()
            assert context["correlation_id"] == correlation_id
            assert context["user_id"] == "user789"

        # Context should be cleared after exiting
        assert get_correlation_id() is None


class TestSensitiveDataFilter:
    """Test sensitive data filtering."""

    def test_filter_dict_with_sensitive_keys(self):
        """Test filtering dictionary with sensitive keys."""
        filter_obj = SensitiveDataFilter(
            sensitive_keys=["password", "api_key", "secret"]
        )

        data = {
            "username": "user123",
            "password": "secret",
            "api_key": "key123",
            "email": "user@example.com",
        }

        result = filter_obj._redact_dict(data)

        assert result["username"] == "user123"
        assert result["password"] == "[REDACTED]"
        assert result["api_key"] == "[REDACTED]"
        assert result["email"] == "user@example.com"

    def test_filter_nested_dict(self):
        """Test filtering nested dictionary."""
        filter_obj = SensitiveDataFilter(sensitive_keys=["password"])

        data = {
            "user": {
                "name": "John",
                "password": "secret",
            }
        }

        result = filter_obj._redact_dict(data)

        assert result["user"]["name"] == "John"
        assert result["user"]["password"] == "[REDACTED]"


class TestLogContext:
    """Test LogContext functionality."""

    def setup_method(self):
        """Setup for each test."""
        clear_context()

    def test_log_context_sets_values(self):
        """Test that LogContext sets context values."""
        with LogContext(
            correlation_id="corr123",
            trace_id="trace456",
            user_id="user789",
        ):
            context = get_all_context()
            assert context["correlation_id"] == "corr123"
            assert context["trace_id"] == "trace456"
            assert context["user_id"] == "user789"

    def test_log_context_restores_previous_values(self):
        """Test that LogContext restores previous values."""
        set_correlation_id("original")

        with LogContext(correlation_id="temporary"):
            assert get_correlation_id() == "temporary"

        assert get_correlation_id() == "original"

    def test_nested_log_context(self):
        """Test nested LogContext."""
        with LogContext(correlation_id="outer"):
            assert get_correlation_id() == "outer"

            with LogContext(correlation_id="inner"):
                assert get_correlation_id() == "inner"

            assert get_correlation_id() == "outer"

    def test_log_context_with_extra_fields(self):
        """Test LogContext with extra fields."""
        with LogContext(
            correlation_id="test",
            job_id="job123",
            custom_field="value",
        ):
            context = get_all_context()
            assert context["correlation_id"] == "test"
            assert context["job_id"] == "job123"
            assert context["custom_field"] == "value"


@pytest.mark.asyncio
class TestHealthChecks:
    """Test health check functionality."""

    async def test_health_check_result_structure(self):
        """Test CheckResult structure."""
        from observability.health import CheckResult, HealthStatus

        result = CheckResult(
            name="test-check",
            status=HealthStatus.HEALTHY,
            message="Check passed",
            duration_ms=10.5,
        )

        assert result.name == "test-check"
        assert result.status == HealthStatus.HEALTHY
        assert result.message == "Check passed"
        assert result.duration_ms == 10.5


def test_observability_config():
    """Test ObservabilitySettings configuration."""
    settings = ObservabilitySettings(
        service_name="test-service",
        service_version="1.0.0",
        environment="test",
        log_level=LogLevel.DEBUG,
        log_format=LogFormat.JSON,
        metrics_enabled=True,
        tracing_enabled=True,
        health_check_enabled=True,
    )

    assert settings.service_name == "test-service"
    assert settings.service_version == "1.0.0"
    assert settings.environment == "test"
    assert settings.log_level == LogLevel.DEBUG
    assert settings.log_format == LogFormat.JSON
    assert settings.metrics_enabled is True
    assert settings.tracing_enabled is True
    assert settings.health_check_enabled is True
    assert settings.is_development() is False  # test != dev
