"""Observability configuration."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LogLevel(str, Enum):
    """Supported log levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class LogFormat(str, Enum):
    """Supported log formats."""

    JSON = "json"
    TEXT = "text"


class ObservabilitySettings(BaseSettings):
    """
    Observability configuration.

    Controls structured logging, tracing, metrics, and health checks.
    """

    model_config = SettingsConfigDict(
        env_prefix="OBSERVABILITY_",
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    # Logging
    log_level: LogLevel = Field(default=LogLevel.INFO, description="Log level")
    log_format: LogFormat = Field(
        default=LogFormat.JSON, description="Log format (json or text)"
    )
    log_enable_correlation_id: bool = Field(
        default=True, description="Enable correlation ID tracking"
    )
    log_enable_trace_id: bool = Field(default=True, description="Enable trace ID tracking")
    log_filter_sensitive_data: bool = Field(
        default=True, description="Filter sensitive data from logs"
    )

    # Sensitive keys to filter from logs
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
            "ssn",
            "credit_card",
        ],
        description="List of keys to redact from logs",
    )

    # Tracing
    tracing_enabled: bool = Field(default=True, description="Enable distributed tracing")
    tracing_sample_rate: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Tracing sample rate (0.0 to 1.0)"
    )
    tracing_exporter: Literal["console", "otlp", "jaeger", "zipkin"] = Field(
        default="console", description="Tracing exporter backend"
    )
    tracing_endpoint: str | None = Field(
        default=None, description="Tracing collector endpoint (for OTLP/Jaeger/Zipkin)"
    )

    # Metrics
    metrics_enabled: bool = Field(default=True, description="Enable metrics collection")
    metrics_port: int = Field(
        default=9090, ge=1024, le=65535, description="Prometheus metrics port"
    )
    metrics_path: str = Field(default="/metrics", description="Metrics endpoint path")

    # Health Checks
    health_check_enabled: bool = Field(default=True, description="Enable health check endpoints")
    health_check_database: bool = Field(
        default=True, description="Include database in health checks"
    )
    health_check_redis: bool = Field(default=True, description="Include Redis in health checks")
    health_check_timeout_seconds: float = Field(
        default=5.0, gt=0.0, description="Health check timeout"
    )

    # Service identification (should be set by each service)
    service_name: str = Field(default="unknown-service", description="Service name")
    service_version: str = Field(default="0.1.0", description="Service version")
    environment: str = Field(default="dev", description="Environment (dev, qa, staging, prod)")

    def is_production(self) -> bool:
        """Check if running in production."""
        return self.environment == "prod"

    def is_development(self) -> bool:
        """Check if running in development."""
        return self.environment == "dev"
