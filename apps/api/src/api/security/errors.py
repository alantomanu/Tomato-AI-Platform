"""Secure error handling to prevent information disclosure.

Implements:
- Safe error responses (no stack traces to clients)
- Detailed server-side logging
- Error classification
- Security event detection
"""

import logging
import traceback
from typing import Any

from fastapi import Request, status
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class SecureErrorResponse:
    """Generate secure error responses that don't leak sensitive information."""

    # Error codes for client responses (don't reveal internal details)
    ERROR_CODES = {
        "authentication_failed": "Authentication failed",
        "authorization_failed": "You don't have permission to access this resource",
        "invalid_input": "Invalid input provided",
        "resource_not_found": "Resource not found",
        "rate_limit_exceeded": "Too many requests, please try again later",
        "internal_error": "An unexpected error occurred",
        "service_unavailable": "Service temporarily unavailable",
        "validation_error": "Validation error",
        "csrf_token_invalid": "Security token validation failed",
        "session_expired": "Your session has expired",
        "token_expired": "Your authentication token has expired",
    }

    @staticmethod
    def create_error_response(
        error_code: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: dict[str, Any] | None = None,
        include_details_in_response: bool = False,
    ) -> JSONResponse:
        """Create a secure error response.

        Args:
            error_code: Error code key from ERROR_CODES
            status_code: HTTP status code
            details: Additional error details (for logging only)
            include_details_in_response: Whether to include details in client response
                                        (should be False in production)

        Returns:
            JSONResponse with safe error information
        """
        response_data = {
            "error": SecureErrorResponse.ERROR_CODES.get(
                error_code, "An error occurred"
            ),
            "code": error_code,
        }

        # Only include details if explicitly requested (e.g., development environment)
        if include_details_in_response and details:
            response_data["details"] = details

        # Log full details server-side
        logger.error(
            f"Error response: {error_code}",
            extra={
                "error_code": error_code,
                "status_code": status_code,
                "details": details or {},
            },
        )

        return JSONResponse(
            status_code=status_code,
            content=response_data,
        )


async def handle_validation_error(
    request: Request,
    exc: Exception,
    is_production: bool = True,
) -> JSONResponse:
    """Handle validation errors securely.

    Args:
        request: FastAPI request
        exc: Validation exception
        is_production: Whether running in production (affects detail level)

    Returns:
        Secure error response
    """
    # Extract validation error details
    validation_errors = []
    if hasattr(exc, "errors"):
        for error in exc.errors():
            validation_errors.append({
                "field": ".".join(str(loc) for loc in error.get("loc", [])),
                "message": error.get("msg", "Invalid value"),
                "type": error.get("type", "validation_error"),
            })

    # Log detailed error server-side
    logger.warning(
        "Validation error",
        extra={
            "path": request.url.path,
            "method": request.method,
            "validation_errors": validation_errors,
        },
    )

    # Return safe response
    response_data = {
        "error": "Validation error",
        "code": "validation_error",
    }

    # In development, include detailed validation errors
    # In production, only include sanitized field names
    if not is_production:
        response_data["errors"] = validation_errors
    else:
        # Only include field names, not values or detailed messages
        response_data["errors"] = [
            {"field": err["field"], "message": "Invalid value"}
            for err in validation_errors
        ]

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=response_data,
    )


async def handle_unexpected_error(
    request: Request,
    exc: Exception,
    is_production: bool = True,
) -> JSONResponse:
    """Handle unexpected errors securely.

    Args:
        request: FastAPI request
        exc: Exception that was raised
        is_production: Whether running in production (affects detail level)

    Returns:
        Secure error response
    """
    # Get stack trace for logging
    tb = traceback.format_exc()

    # Log full error details server-side
    logger.exception(
        "Unexpected error",
        extra={
            "path": request.url.path,
            "method": request.method,
            "exception_type": type(exc).__name__,
            "exception_message": str(exc),
            "traceback": tb,
        },
    )

    # Return safe response (no stack trace or internal details)
    response_data = {
        "error": "An unexpected error occurred",
        "code": "internal_error",
    }

    # In development, include exception type (but not message or stack trace)
    if not is_production:
        response_data["exception_type"] = type(exc).__name__

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=response_data,
    )


class ErrorClassifier:
    """Classify errors to detect potential security issues."""

    @staticmethod
    def is_security_relevant(exc: Exception) -> bool:
        """Determine if an error is security-relevant.

        Args:
            exc: Exception to classify

        Returns:
            True if error may indicate a security issue
        """
        security_indicators = [
            "authentication",
            "authorization",
            "permission",
            "forbidden",
            "unauthorized",
            "csrf",
            "token",
            "session",
            "sql injection",
            "xss",
            "injection",
        ]

        exception_str = str(exc).lower()
        exception_type = type(exc).__name__.lower()

        return any(
            indicator in exception_str or indicator in exception_type
            for indicator in security_indicators
        )

    @staticmethod
    def classify_error(exc: Exception) -> str:
        """Classify error into categories.

        Args:
            exc: Exception to classify

        Returns:
            Error category
        """
        exception_type = type(exc).__name__

        # Map exception types to categories
        category_mapping = {
            "AuthenticationError": "authentication",
            "PermissionError": "authorization",
            "ValidationError": "validation",
            "ValueError": "validation",
            "KeyError": "invalid_input",
            "TypeError": "invalid_input",
            "NotFoundError": "not_found",
            "TimeoutError": "timeout",
            "ConnectionError": "connection",
            "DatabaseError": "database",
        }

        return category_mapping.get(exception_type, "unknown")


def log_security_relevant_error(
    request: Request,
    exc: Exception,
    classification: str,
):
    """Log security-relevant errors with additional context.

    Args:
        request: FastAPI request
        exc: Exception that occurred
        classification: Error classification
    """
    logger.warning(
        f"Security-relevant error: {classification}",
        extra={
            "event_type": "security_error",
            "classification": classification,
            "exception_type": type(exc).__name__,
            "exception_message": str(exc),
            "path": request.url.path,
            "method": request.method,
            "client_ip": request.client.host if request.client else None,
            "user_agent": request.headers.get("user-agent"),
        },
    )
