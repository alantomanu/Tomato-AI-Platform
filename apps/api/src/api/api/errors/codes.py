"""Centralized error codes for API responses.

Error codes are stable identifiers that clients can rely on.
They enable i18n and structured error handling.
"""

from enum import StrEnum


class ErrorCode(StrEnum):
    """Standardized error codes for API responses."""

    # Validation errors (4xx)
    INVALID_REQUEST = "INVALID_REQUEST"
    MISSING_REQUIRED_FIELD = "MISSING_REQUIRED_FIELD"
    INVALID_FIELD_VALUE = "INVALID_FIELD_VALUE"
    VALIDATION_FAILED = "VALIDATION_FAILED"

    # Resource errors (4xx)
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    PLATFORM_USER_NOT_FOUND = "PLATFORM_USER_NOT_FOUND"
    SESSION_NOT_FOUND = "SESSION_NOT_FOUND"

    # Business logic errors (4xx)
    BUSINESS_RULE_VIOLATION = "BUSINESS_RULE_VIOLATION"
    DUPLICATE_RESOURCE = "DUPLICATE_RESOURCE"

    # Authentication errors (4xx)
    INVALID_TOKEN = "INVALID_TOKEN"
    EXPIRED_TOKEN = "EXPIRED_TOKEN"
    TOKEN_ALREADY_USED = "TOKEN_ALREADY_USED"
    SESSION_INVALID = "SESSION_INVALID"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    SESSION_REVOKED = "SESSION_REVOKED"
    AUTH_ERROR = "AUTH_ERROR"
    FACIAL_LOGIN_NOT_RECOGNIZED = "FACIAL_LOGIN_NOT_RECOGNIZED"

    # Authorization errors (4xx)
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"

    # Rate limiting (4xx)
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"

    # Server errors (5xx)
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"
    # Database schema is behind application code (run Alembic migrations).
    SCHEMA_OUTDATED = "schema_outdated"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    EXTERNAL_SERVICE_ERROR = "EXTERNAL_SERVICE_ERROR"
    DATABASE_ERROR = "DATABASE_ERROR"
    AI_SERVICE_ERROR = "AI_SERVICE_ERROR"
