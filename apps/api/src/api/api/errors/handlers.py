"""Exception handlers for API layer.

Converts internal exceptions to client-safe HTTP responses.
All internal errors are logged, but only safe messages are returned to clients.
"""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import Any

from domain.errors.auth_errors import AuthenticationError
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from api.api.errors.codes import ErrorCode
from api.api.errors.messages import ErrorMessages

logger = logging.getLogger(__name__)


class APIError(Exception):
    """Base exception for API errors with structured error codes."""

    def __init__(
        self,
        code: ErrorCode,
        status_code: HTTPStatus,
        detail: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> None:
        """Initialize API error with code and status."""
        self.code = code
        self.status_code = status_code
        self.detail = detail or ErrorMessages.get(code)
        self.context = context or {}
        super().__init__(self.detail)


class ApplicationError(APIError):
    """Application layer error that maps to a client error (4xx)."""

    def __init__(
        self,
        code: ErrorCode,
        detail: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> None:
        """Initialize application error with 400 status by default."""
        super().__init__(
            code=code,
            status_code=HTTPStatus.BAD_REQUEST,
            detail=detail,
            context=context,
        )


class ResourceNotFoundError(APIError):
    """Resource not found error (404)."""

    def __init__(
        self,
        code: ErrorCode = ErrorCode.RESOURCE_NOT_FOUND,
        detail: str | None = None,
    ) -> None:
        """Initialize resource not found error."""
        super().__init__(
            code=code,
            status_code=HTTPStatus.NOT_FOUND,
            detail=detail,
        )


def _build_error_response(
    code: ErrorCode,
    detail: str,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build standardized error response payload."""
    response: dict[str, Any] = {
        "error_code": code.value,
        "detail": detail,
    }
    if context:
        response["context"] = context
    return response


def _map_auth_error_to_code_and_status(
    error: Exception,
) -> tuple[ErrorCode, HTTPStatus]:
    """Map domain authentication errors to API error codes and HTTP status."""
    from domain.errors.auth_errors import (
        AuthenticationError,
        ExpiredTokenError,
        FacialLoginNotRecognizedError,
        InsufficientPermissionsError,
        InvalidTokenError,
        SessionExpiredError,
        SessionInvalidError,
        SessionNotFoundError,
        SessionRevokedError,
        TokenAlreadyUsedError,
        UnauthorizedError,
    )

    error_mapping: dict[type, tuple[ErrorCode, HTTPStatus]] = {
        FacialLoginNotRecognizedError: (
            ErrorCode.FACIAL_LOGIN_NOT_RECOGNIZED,
            HTTPStatus.UNAUTHORIZED,
        ),
        InvalidTokenError: (ErrorCode.INVALID_TOKEN, HTTPStatus.UNAUTHORIZED),
        ExpiredTokenError: (ErrorCode.EXPIRED_TOKEN, HTTPStatus.UNAUTHORIZED),
        TokenAlreadyUsedError: (ErrorCode.TOKEN_ALREADY_USED, HTTPStatus.UNAUTHORIZED),
        SessionNotFoundError: (ErrorCode.SESSION_NOT_FOUND, HTTPStatus.UNAUTHORIZED),
        SessionInvalidError: (ErrorCode.SESSION_INVALID, HTTPStatus.UNAUTHORIZED),
        SessionExpiredError: (ErrorCode.SESSION_EXPIRED, HTTPStatus.UNAUTHORIZED),
        SessionRevokedError: (ErrorCode.SESSION_REVOKED, HTTPStatus.UNAUTHORIZED),
        UnauthorizedError: (ErrorCode.UNAUTHORIZED, HTTPStatus.UNAUTHORIZED),
        InsufficientPermissionsError: (
            ErrorCode.INSUFFICIENT_PERMISSIONS,
            HTTPStatus.FORBIDDEN,
        ),
    }

    result = error_mapping.get(type(error))
    if result:
        return result

    if isinstance(error, AuthenticationError):
        return (ErrorCode.AUTH_ERROR, HTTPStatus.UNAUTHORIZED)

    return (ErrorCode.INTERNAL_SERVER_ERROR, HTTPStatus.INTERNAL_SERVER_ERROR)


async def handle_authentication_error(
    request: Request,
    exc: AuthenticationError,
) -> JSONResponse:
    """Return a client-safe JSON response for domain authentication errors.

    Used by route handlers and registered as the global exception handler.
    """
    error_code, status_code = _map_auth_error_to_code_and_status(exc)
    message = ErrorMessages.get(error_code)

    logger.warning(
        f"Authentication error: {exc.__class__.__name__} - {exc.message}",
        extra={
            "error_code": error_code.value,
            "path": request.url.path,
            "method": request.method,
        },
    )

    return JSONResponse(
        status_code=status_code,
        content=_build_error_response(
            code=error_code,
            detail=message,
        ),
    )


def register_api_exception_handlers(app: FastAPI) -> None:
    """Register exception handlers for the FastAPI application."""

    @app.exception_handler(APIError)
    async def handle_api_error(_: Request, exc: APIError) -> JSONResponse:
        """Handle structured API errors."""
        logger.warning(
            "API error occurred",
            extra={
                "error_code": exc.code.value,
                "status_code": exc.status_code,
                "detail": exc.detail,
                "context": exc.context,
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_build_error_response(
                code=exc.code,
                detail=exc.detail,
                context=exc.context if exc.context else None,
            ),
        )

    app.add_exception_handler(AuthenticationError, handle_authentication_error)

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Handle FastAPI request validation errors."""
        logger.warning("Request validation error", extra={"errors": exc.errors()})
        return JSONResponse(
            status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
            content=_build_error_response(
                code=ErrorCode.VALIDATION_FAILED,
                detail=ErrorMessages.get(ErrorCode.VALIDATION_FAILED),
                context={"validation_errors": exc.errors()},
            ),
        )

    @app.exception_handler(ValidationError)
    async def handle_pydantic_validation_error(_: Request, exc: ValidationError) -> JSONResponse:
        """Handle Pydantic validation errors."""
        logger.warning("Pydantic validation error", extra={"errors": exc.errors()})
        return JSONResponse(
            status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
            content=_build_error_response(
                code=ErrorCode.VALIDATION_FAILED,
                detail=ErrorMessages.get(ErrorCode.VALIDATION_FAILED),
                context={"validation_errors": exc.errors()},
            ),
        )

    @app.exception_handler(ValueError)
    async def handle_value_error(_: Request, exc: ValueError) -> JSONResponse:
        """Handle ValueError from application layer."""
        error_message = str(exc)
        logger.warning(
            "ValueError occurred",
            extra={"error_message": error_message},
        )

        code = _map_value_error_to_code(error_message)

        return JSONResponse(
            status_code=HTTPStatus.BAD_REQUEST,
            content=_build_error_response(
                code=code,
                detail=ErrorMessages.get(code),
            ),
        )

    @app.exception_handler(RuntimeError)
    async def handle_runtime_error(request: Request, exc: RuntimeError) -> JSONResponse:
        """Handle RuntimeError from application layer."""
        logger.error(
            "Runtime error occurred",
            extra={
                "error_message": str(exc),
                "path": request.url.path,
                "method": request.method,
            },
            exc_info=True,
        )

        return JSONResponse(
            status_code=HTTPStatus.SERVICE_UNAVAILABLE,
            content=_build_error_response(
                code=ErrorCode.SERVICE_UNAVAILABLE,
                detail=ErrorMessages.get(ErrorCode.SERVICE_UNAVAILABLE),
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        """Handle unexpected exceptions."""
        logger.error(
            "Unexpected error occurred",
            extra={
                "exception_type": type(exc).__name__,
                "path": request.url.path,
                "method": request.method,
            },
            exc_info=True,
        )

        return JSONResponse(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            content=_build_error_response(
                code=ErrorCode.INTERNAL_SERVER_ERROR,
                detail=ErrorMessages.get(ErrorCode.INTERNAL_SERVER_ERROR),
            ),
        )


def _map_value_error_to_code(error_message: str) -> ErrorCode:
    """Map ValueError message to appropriate error code."""
    message_lower = error_message.lower()

    if "platform_user not found" in message_lower:
        return ErrorCode.PLATFORM_USER_NOT_FOUND
    elif "session not found" in message_lower:
        return ErrorCode.SESSION_NOT_FOUND
    else:
        return ErrorCode.BUSINESS_RULE_VIOLATION
