"""Logging filters for sensitive data and context."""

from __future__ import annotations

import logging
import re
from typing import Any


class SensitiveDataFilter(logging.Filter):
    """
    Filter that redacts sensitive data from log records.

    Searches for sensitive keys in log records and replaces their values with [REDACTED].
    """

    def __init__(self, sensitive_keys: list[str]) -> None:
        """
        Initialize filter with sensitive keys to redact.

        Args:
            sensitive_keys: List of keys to redact (case-insensitive)
        """
        super().__init__()
        self.sensitive_patterns = [
            re.compile(rf"\b{key}\b", re.IGNORECASE) for key in sensitive_keys
        ]
        self.sensitive_keys_lower = [key.lower() for key in sensitive_keys]

    def filter(self, record: logging.LogRecord) -> bool:
        """
        Filter log record and redact sensitive data.

        Args:
            record: Log record to filter

        Returns:
            True to allow the record through (always True, we modify in place)
        """
        # Redact sensitive data from message
        if isinstance(record.msg, str):
            record.msg = self._redact_string(record.msg)

        # Redact sensitive data from args
        if record.args:
            record.args = self._redact_value(record.args)

        # Redact sensitive data from extra fields
        if hasattr(record, "__dict__"):
            for key, value in record.__dict__.items():
                if key.startswith("_") or key in logging.LogRecord.__dict__:
                    continue
                if self._is_sensitive_key(key):
                    setattr(record, key, "[REDACTED]")
                elif isinstance(value, dict):
                    setattr(record, key, self._redact_dict(value))
                elif isinstance(value, (list, tuple)):
                    setattr(record, key, self._redact_sequence(value))
                elif isinstance(value, str):
                    setattr(record, key, self._redact_string(value))

        return True

    def _is_sensitive_key(self, key: str) -> bool:
        """
        Check if a key is sensitive.

        Args:
            key: Key to check

        Returns:
            True if key is sensitive
        """
        key_lower = key.lower()
        return any(sensitive in key_lower for sensitive in self.sensitive_keys_lower)

    def _redact_string(self, value: str) -> str:
        """
        Redact sensitive patterns from string.

        Args:
            value: String to redact

        Returns:
            Redacted string
        """
        # Look for key=value patterns and redact sensitive ones
        for pattern in self.sensitive_patterns:
            value = pattern.sub(lambda m: f"{m.group(0)}=[REDACTED]", value)
        return value

    def _redact_dict(self, data: dict[str, Any]) -> dict[str, Any]:
        """
        Redact sensitive data from dictionary.

        Args:
            data: Dictionary to redact

        Returns:
            Redacted dictionary
        """
        redacted = {}
        for key, value in data.items():
            if self._is_sensitive_key(key):
                redacted[key] = "[REDACTED]"
            else:
                redacted[key] = self._redact_value(value)
        return redacted

    def _redact_sequence(self, data: list[Any] | tuple[Any, ...]) -> list[Any] | tuple[Any, ...]:
        """
        Redact sensitive data from sequence.

        Args:
            data: Sequence to redact

        Returns:
            Redacted sequence
        """
        redacted = [self._redact_value(item) for item in data]
        return tuple(redacted) if isinstance(data, tuple) else redacted

    def _redact_value(self, value: Any) -> Any:
        """
        Redact value based on its type.

        Args:
            value: Value to redact

        Returns:
            Redacted value
        """
        if isinstance(value, dict):
            return self._redact_dict(value)
        elif isinstance(value, (list, tuple)):
            return self._redact_sequence(value)
        elif isinstance(value, str):
            return self._redact_string(value)
        else:
            return value
