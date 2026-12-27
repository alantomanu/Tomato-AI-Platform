"""Secure logging utilities with sensitive data masking.

Implements:
- Sensitive field masking
- Email masking
- IP address masking
- Token/secret redaction
- Structured logging helpers
"""

import logging
import re
from typing import Any

from api.security.config import LoggingSecuritySettings


class SensitiveDataFilter(logging.Filter):
    """Filter to mask sensitive data in log records."""

    def __init__(self, settings: LoggingSecuritySettings):
        super().__init__()
        self.settings = settings
        self.email_pattern = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
        # IPv4 pattern
        self.ipv4_pattern = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')

    def _mask_email(self, text: str) -> str:
        """Mask email addresses in text."""
        if not self.settings.email_masking_enabled:
            return text

        def mask_email_match(match):
            email = match.group(0)
            local, domain = email.split('@')
            # Keep first char of local part and domain
            masked_local = local[0] + '*' * (len(local) - 1) if len(local) > 1 else '*'
            return f"{masked_local}@{domain}"

        return self.email_pattern.sub(mask_email_match, text)

    def _mask_ip(self, text: str) -> str:
        """Mask IP addresses in text."""
        if not self.settings.ip_masking_enabled:
            return text

        def mask_ip_match(match):
            ip = match.group(0)
            parts = ip.split('.')
            # Mask last octet
            return '.'.join(parts[:3] + ['***'])

        return self.ipv4_pattern.sub(mask_ip_match, text)

    def _mask_dict_values(self, data: dict[str, Any]) -> dict[str, Any]:
        """Recursively mask sensitive values in dictionary."""
        if not self.settings.mask_sensitive_data:
            return data

        masked = {}
        for key, value in data.items():
            key_lower = key.lower()

            # Check if key is sensitive
            is_sensitive = any(
                sensitive_field in key_lower
                for sensitive_field in self.settings.sensitive_fields
            )

            if is_sensitive:
                # Mask the value
                masked[key] = "***REDACTED***"
            elif isinstance(value, dict):
                # Recursively mask nested dictionaries
                masked[key] = self._mask_dict_values(value)
            elif isinstance(value, list):
                # Mask list items
                masked[key] = [
                    self._mask_dict_values(item) if isinstance(item, dict) else item
                    for item in value
                ]
            elif isinstance(value, str):
                # Apply email and IP masking to string values
                masked_value = self._mask_email(value)
                masked_value = self._mask_ip(masked_value)
                masked[key] = masked_value
            else:
                masked[key] = value

        return masked

    def filter(self, record: logging.LogRecord) -> bool:
        """Filter and mask sensitive data in log record."""
        # Mask message
        if isinstance(record.msg, str):
            record.msg = self._mask_email(record.msg)
            record.msg = self._mask_ip(record.msg)

        # Mask extra fields
        if hasattr(record, '__dict__'):
            # Create a copy of extra fields
            extra = {}
            for key, value in record.__dict__.items():
                if key not in ['name', 'msg', 'args', 'created', 'filename', 'funcName',
                              'levelname', 'levelno', 'lineno', 'module', 'msecs', 'pathname',
                              'process', 'processName', 'relativeCreated', 'thread', 'threadName']:
                    if isinstance(value, dict):
                        extra[key] = self._mask_dict_values(value)
                    elif isinstance(value, str):
                        extra[key] = self._mask_email(self._mask_ip(value))
                    else:
                        extra[key] = value

            # Update record with masked extra fields
            for key, value in extra.items():
                setattr(record, key, value)

        return True


def mask_sensitive_data(data: dict[str, Any], settings: LoggingSecuritySettings) -> dict[str, Any]:
    """Mask sensitive data in a dictionary.

    Args:
        data: Dictionary potentially containing sensitive data
        settings: Logging security settings

    Returns:
        Dictionary with sensitive values masked
    """
    if not settings.mask_sensitive_data:
        return data

    masked = {}
    for key, value in data.items():
        key_lower = key.lower()

        # Check if key is sensitive
        is_sensitive = any(
            sensitive_field in key_lower
            for sensitive_field in settings.sensitive_fields
        )

        if is_sensitive:
            masked[key] = "***REDACTED***"
        elif isinstance(value, dict):
            masked[key] = mask_sensitive_data(value, settings)
        elif isinstance(value, list):
            masked[key] = [
                mask_sensitive_data(item, settings) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            masked[key] = value

    return masked


def setup_secure_logging(settings: LoggingSecuritySettings):
    """Setup secure logging configuration.

    Args:
        settings: Logging security settings
    """
    # Get root logger
    root_logger = logging.getLogger()

    # Add sensitive data filter to all handlers
    sensitive_filter = SensitiveDataFilter(settings)
    for handler in root_logger.handlers:
        handler.addFilter(sensitive_filter)


class SecurityLogger:
    """Logger for security-related events."""

    def __init__(self, name: str, settings: LoggingSecuritySettings):
        self.logger = logging.getLogger(f"security.{name}")
        self.settings = settings

    def log_auth_failure(
        self,
        email: str | None = None,
        reason: str = "unknown",
        ip_address: str | None = None,
        user_agent: str | None = None,
    ):
        """Log authentication failure."""
        if not self.settings.log_auth_failures:
            return

        self.logger.warning(
            "Authentication failed",
            extra={
                "event_type": "auth_failure",
                "email": email,
                "reason": reason,
                "ip_address": ip_address,
                "user_agent": user_agent,
            },
        )

    def log_rate_limit_violation(
        self,
        client_id: str,
        endpoint: str,
        limit: int,
        window_seconds: int,
    ):
        """Log rate limit violation."""
        if not self.settings.log_rate_limit_violations:
            return

        self.logger.warning(
            "Rate limit exceeded",
            extra={
                "event_type": "rate_limit_violation",
                "client_id": client_id,
                "endpoint": endpoint,
                "limit": limit,
                "window_seconds": window_seconds,
            },
        )

    def log_suspicious_activity(
        self,
        activity_type: str,
        details: dict[str, Any],
        severity: str = "medium",
    ):
        """Log suspicious activity."""
        if not self.settings.log_suspicious_activity:
            return

        self.logger.warning(
            f"Suspicious activity detected: {activity_type}",
            extra={
                "event_type": "suspicious_activity",
                "activity_type": activity_type,
                "severity": severity,
                **details,
            },
        )

    def log_security_event(
        self,
        event_type: str,
        message: str,
        **kwargs,
    ):
        """Log generic security event."""
        self.logger.info(
            message,
            extra={
                "event_type": event_type,
                **kwargs,
            },
        )
