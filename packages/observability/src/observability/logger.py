"""Structured logging with JSON formatting and context propagation."""

from __future__ import annotations

import logging
import sys
from typing import Any

from pythonjsonlogger import jsonlogger

from observability.config import LogFormat, ObservabilitySettings
from observability.context import get_all_context
from observability.filters import SensitiveDataFilter


class ContextualJsonFormatter(jsonlogger.JsonFormatter):
    """
    JSON formatter that includes context from contextvars.

    Automatically includes correlation_id, trace_id, request_id, user_id, etc.
    """

    def __init__(
        self,
        service_name: str,
        service_version: str,
        environment: str,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """
        Initialize formatter with service metadata.

        Args:
            service_name: Name of the service
            service_version: Version of the service
            environment: Environment (dev, qa, staging, prod)
        """
        super().__init__(*args, **kwargs)
        self.service_name = service_name
        self.service_version = service_version
        self.environment = environment

    def add_fields(
        self,
        log_record: dict[str, Any],
        record: logging.LogRecord,
        message_dict: dict[str, Any],
    ) -> None:
        """
        Add custom fields to log record.

        Args:
            log_record: Dictionary to be logged as JSON
            record: Original LogRecord
            message_dict: Message dictionary from format()
        """
        super().add_fields(log_record, record, message_dict)

        # Add timestamp in ISO format
        log_record["timestamp"] = self.formatTime(record, "%Y-%m-%dT%H:%M:%S.%fZ")

        # Add service metadata
        log_record["service_name"] = self.service_name
        log_record["service_version"] = self.service_version
        log_record["environment"] = self.environment

        # Add log metadata
        log_record["level"] = record.levelname
        log_record["logger_name"] = record.name

        # Add source information
        log_record["source"] = {
            "file": record.pathname,
            "line": record.lineno,
            "function": record.funcName,
        }

        # Add context from contextvars
        context = get_all_context()
        log_record.update(context)

        # If there's an exception, format it
        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)


class ContextualTextFormatter(logging.Formatter):
    """
    Text formatter that includes context from contextvars.

    For development/debugging with human-readable logs.
    """

    def __init__(
        self,
        service_name: str,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """
        Initialize formatter with service metadata.

        Args:
            service_name: Name of the service
        """
        super().__init__(*args, **kwargs)
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        """
        Format log record with context.

        Args:
            record: Log record to format

        Returns:
            Formatted log string
        """
        # Get context
        context = get_all_context()

        # Build context string
        context_parts = []
        if "correlation_id" in context:
            context_parts.append(f"cid={context['correlation_id'][:8]}")
        if "request_id" in context:
            context_parts.append(f"rid={context['request_id'][:8]}")
        if "user_id" in context:
            context_parts.append(f"uid={context['user_id']}")

        context_str = f"[{' '.join(context_parts)}]" if context_parts else ""

        # Format base message
        base_msg = super().format(record)

        # Combine with context
        if context_str:
            return f"{base_msg} {context_str}"
        return base_msg


def setup_logging(settings: ObservabilitySettings) -> None:
    """
    Setup logging configuration for the service.

    Args:
        settings: Observability settings
    """
    # Remove existing handlers
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Create handler
    handler = logging.StreamHandler(sys.stdout)

    # Create formatter based on format setting
    if settings.log_format == LogFormat.JSON:
        formatter = ContextualJsonFormatter(
            service_name=settings.service_name,
            service_version=settings.service_version,
            environment=settings.environment,
        )
    else:
        formatter = ContextualTextFormatter(
            service_name=settings.service_name,
            fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    handler.setFormatter(formatter)

    # Add sensitive data filter if enabled
    if settings.log_filter_sensitive_data:
        sensitive_filter = SensitiveDataFilter(sensitive_keys=settings.sensitive_keys)
        handler.addFilter(sensitive_filter)

    # Configure root logger
    root_logger.addHandler(handler)
    root_logger.setLevel(settings.log_level.value)

    # Set level for noisy libraries
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("asyncio").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance.

    Args:
        name: Logger name (typically __name__)

    Returns:
        Logger instance with structured logging
    """
    return logging.getLogger(name)
