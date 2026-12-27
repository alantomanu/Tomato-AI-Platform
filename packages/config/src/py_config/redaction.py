"""Utilities for redacting sensitive information from logs and outputs."""

from __future__ import annotations

import re
from typing import Any

# Default sensitive key patterns (case-insensitive)
DEFAULT_SENSITIVE_PATTERNS = [
    "password",
    "passwd",
    "pwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "api-key",
    "private_key",
    "privatekey",
    "private-key",
    "jwt",
    "jwt_secret",
    "access_token",
    "refresh_token",
    "auth",
    "authorization",
    "credential",
    "credentials",
    "ssn",
    "social_security",
    "credit_card",
    "card_number",
    "cvv",
    "pin",
    "otp",
]

# Regex patterns for detecting secrets in strings
SECRET_VALUE_PATTERNS = [
    # AWS Access Key ID
    re.compile(r"AKIA[0-9A-Z]{16}"),
    # AWS Secret Access Key
    re.compile(r"(?i)aws(.{0,20})?['\"][0-9a-zA-Z/+]{40}['\"]"),
    # Generic API Key patterns
    re.compile(r"(?i)api[_-]?key['\"]?\s*[:=]\s*['\"]?[0-9a-zA-Z_\-]{20,}['\"]?"),
    # JWT tokens
    re.compile(r"eyJ[A-Za-z0-9_-]*\.eyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]*"),
    # Generic secret patterns
    re.compile(r"(?i)secret['\"]?\s*[:=]\s*['\"]?[0-9a-zA-Z_\-]{20,}['\"]?"),
    # GitHub classic PAT (ghp_ + 36) and shorter test / rotated tokens
    re.compile(r"ghp_[0-9a-zA-Z]{20,}"),
    # Generic tokens
    re.compile(r"(?i)token['\"]?\s*[:=]\s*['\"]?[0-9a-zA-Z_\-]{20,}['\"]?"),
]

REDACTED_TEXT = "[REDACTED]"


def should_redact_key(key: str, sensitive_patterns: list[str] | None = None) -> bool:
    """
    Check if a key should be redacted based on sensitive patterns.

    Args:
        key: Key name to check
        sensitive_patterns: List of sensitive patterns (uses defaults if None)

    Returns:
        True if key should be redacted
    """
    if sensitive_patterns is None:
        sensitive_patterns = DEFAULT_SENSITIVE_PATTERNS

    key_lower = key.lower()
    return any(pattern.lower() in key_lower for pattern in sensitive_patterns)


def redact_value_if_secret(value: str) -> str:
    """
    Redact value if it appears to be a secret based on pattern matching.

    Args:
        value: Value to check and potentially redact

    Returns:
        Original value or REDACTED_TEXT
    """
    if not isinstance(value, str):
        return value

    # Check if value matches any secret patterns
    for pattern in SECRET_VALUE_PATTERNS:
        if pattern.search(value):
            return REDACTED_TEXT

    return value


def redact_dict(
    data: dict[str, Any],
    sensitive_patterns: list[str] | None = None,
    redact_values: bool = False,
) -> dict[str, Any]:
    """
    Redact sensitive fields in a dictionary.

    Args:
        data: Dictionary to redact
        sensitive_patterns: List of sensitive patterns (uses defaults if None)
        redact_values: If True, also scan values for secret patterns

    Returns:
        Dictionary with sensitive fields redacted
    """
    if not isinstance(data, dict):
        return data

    redacted = {}
    for key, value in data.items():
        # Check if key should be redacted
        if should_redact_key(key, sensitive_patterns):
            redacted[key] = REDACTED_TEXT
        # Recursively redact nested dictionaries
        elif isinstance(value, dict):
            redacted[key] = redact_dict(value, sensitive_patterns, redact_values)
        # Redact lists containing dictionaries
        elif isinstance(value, list):
            redacted[key] = [
                redact_dict(item, sensitive_patterns, redact_values)
                if isinstance(item, dict)
                else (
                    redact_value_if_secret(item)
                    if redact_values and isinstance(item, str)
                    else item
                )
                for item in value
            ]
        # Always strip credentials from connection URLs in logged config.
        elif isinstance(value, str) and "://" in value and "@" in value:
            redacted[key] = redact_url(value)
        # Optionally redact values that look like secrets
        elif redact_values and isinstance(value, str):
            redacted[key] = redact_value_if_secret(value)
        else:
            redacted[key] = value

    return redacted


def redact_string(text: str) -> str:
    """
    Redact secrets from a string using pattern matching.

    Args:
        text: Text to redact

    Returns:
        Text with secrets redacted
    """
    if not isinstance(text, str):
        return text

    result = text
    for pattern in SECRET_VALUE_PATTERNS:
        result = pattern.sub(REDACTED_TEXT, result)

    return result


def redact_url(url: str) -> str:
    """
    Redact credentials from URLs (e.g., database URLs).

    Examples:
        postgresql://user:password@host:5432/db -> postgresql://user:[REDACTED]@host:5432/db
        redis://user:password@host:6379 -> redis://user:[REDACTED]@host:6379

    Args:
        url: URL to redact

    Returns:
        URL with credentials redacted
    """
    if not isinstance(url, str):
        return url

    # Pattern to match credentials in URLs
    credential_pattern = re.compile(
        r"(://[^:/@]+:)([^@]+)(@)"  # Matches ://username:password@
    )

    return credential_pattern.sub(r"\1" + REDACTED_TEXT + r"\3", url)


def safe_repr(obj: Any, max_length: int = 100) -> str:
    """
    Create a safe representation of an object for logging.

    Redacts sensitive information and truncates long strings.

    Args:
        obj: Object to represent
        max_length: Maximum length of string representation

    Returns:
        Safe string representation
    """
    if isinstance(obj, dict):
        redacted = redact_dict(obj, redact_values=True)
        repr_str = str(redacted)
    elif isinstance(obj, str):
        repr_str = redact_string(obj)
    else:
        repr_str = str(obj)

    # Truncate if too long
    if len(repr_str) > max_length:
        repr_str = repr_str[: max_length - 3] + "..."

    return repr_str


class RedactingFormatter:
    """
    Formatter mixin for logging that redacts sensitive information.

    Can be used with Python's logging.Formatter.
    """

    def __init__(self, sensitive_patterns: list[str] | None = None):
        """
        Initialize redacting formatter.

        Args:
            sensitive_patterns: List of sensitive patterns (uses defaults if None)
        """
        self.sensitive_patterns = sensitive_patterns or DEFAULT_SENSITIVE_PATTERNS

    def redact_message(self, message: str) -> str:
        """
        Redact sensitive information from log message.

        Args:
            message: Log message

        Returns:
            Redacted message
        """
        return redact_string(message)

    def redact_record_args(self, args: Any) -> Any:
        """
        Redact sensitive information from log record arguments.

        Args:
            args: Log record arguments

        Returns:
            Redacted arguments
        """
        if isinstance(args, dict):
            return redact_dict(args, self.sensitive_patterns, redact_values=True)
        elif isinstance(args, (list, tuple)):
            return [
                redact_dict(arg, self.sensitive_patterns, redact_values=True)
                if isinstance(arg, dict)
                else redact_string(arg) if isinstance(arg, str) else arg
                for arg in args
            ]
        elif isinstance(args, str):
            return redact_string(args)
        return args
