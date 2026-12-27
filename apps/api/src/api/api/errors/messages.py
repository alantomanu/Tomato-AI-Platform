"""Centralized error messages for API responses.

All client-facing error messages are defined here.
This enables:
- Consistent messaging
- Future i18n support
- Easy message updates without code changes
"""

from api.api.errors.codes import ErrorCode


class ErrorMessages:
    """Centralized repository of error messages mapped to error codes."""

    _messages: dict[ErrorCode, str] = {
        # Validation errors
        ErrorCode.INVALID_REQUEST: "The request is invalid or malformed",
        ErrorCode.MISSING_REQUIRED_FIELD: "A required field is missing from the request",
        ErrorCode.INVALID_FIELD_VALUE: "A field contains an invalid value",
        ErrorCode.VALIDATION_FAILED: "Request validation failed",
        # Resource errors
        ErrorCode.RESOURCE_NOT_FOUND: "The requested resource was not found",
        ErrorCode.PLATFORM_USER_NOT_FOUND: "The specified platform_user member was not found",
        ErrorCode.SESSION_NOT_FOUND: "The specified session was not found",
        # Business logic errors
        ErrorCode.BUSINESS_RULE_VIOLATION: "The operation violates a business rule",
        ErrorCode.DUPLICATE_RESOURCE: "A resource with this identifier already exists",
        # Authentication errors
        ErrorCode.INVALID_TOKEN: "The provided token is invalid",
        ErrorCode.EXPIRED_TOKEN: "The token has expired. Please request a new one",
        ErrorCode.TOKEN_ALREADY_USED: "This token has already been used",
        ErrorCode.SESSION_INVALID: "Your session is invalid. Please log in again",
        ErrorCode.SESSION_EXPIRED: "Your session has expired. Please log in again",
        ErrorCode.SESSION_REVOKED: "Your session has been revoked. Please log in again",
        ErrorCode.AUTH_ERROR: "An authentication error occurred. Please try again",
        ErrorCode.FACIAL_LOGIN_NOT_RECOGNIZED: (
            "We could not match your face to an enrolled account. "
            "If you have not enrolled Face ID yet, complete onboarding first, or use your magic link to sign in."
        ),
        # Authorization errors
        ErrorCode.UNAUTHORIZED: "Authentication is required to access this resource",
        ErrorCode.FORBIDDEN: "You do not have permission to access this resource",
        ErrorCode.INSUFFICIENT_PERMISSIONS: "You do not have sufficient permissions for this operation",
        # Rate limiting
        ErrorCode.RATE_LIMIT_EXCEEDED: "Too many requests. Please try again later",
        # Server errors (no infra jargon in client-facing text — see rule 06)
        ErrorCode.INTERNAL_SERVER_ERROR: (
            "Something went wrong on our side. Please try again in a moment."
        ),
        ErrorCode.SCHEMA_OUTDATED: (
            "This feature isn't available right now. "
            "Contact your platform administrator if this continues."
        ),
        ErrorCode.SERVICE_UNAVAILABLE: "The service is temporarily unavailable",
        ErrorCode.EXTERNAL_SERVICE_ERROR: "An external service is currently unavailable",
        ErrorCode.DATABASE_ERROR: (
            "We couldn't complete that action right now. Please try again in a moment."
        ),
        ErrorCode.AI_SERVICE_ERROR: "The AI service is currently unavailable",
    }

    @classmethod
    def get(cls, code: ErrorCode) -> str:
        """Get the user-facing message for an error code."""
        return cls._messages.get(code, cls._messages[ErrorCode.INTERNAL_SERVER_ERROR])

    @classmethod
    def get_with_context(cls, code: ErrorCode, context: str | None = None) -> str:
        """Append optional context to the base message.

        Do not pass raw exception strings or infra details as ``context`` for client-facing
        responses (rule 06); log those server-side instead.
        """
        base_message = cls.get(code)
        if context:
            return f"{base_message}: {context}"
        return base_message


def get_error_message(code: ErrorCode) -> str:
    """Return the client-facing message for an error code."""
    return ErrorMessages.get(code)
