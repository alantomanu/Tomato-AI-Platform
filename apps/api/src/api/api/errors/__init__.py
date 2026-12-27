"""Centralized error handling for backend-api."""

from api.api.errors.codes import ErrorCode
from api.api.errors.handlers import (
    APIError,
    ApplicationError,
    ResourceNotFoundError,
    register_api_exception_handlers,
)
from api.api.errors.messages import ErrorMessages

__all__ = [
    "ErrorCode",
    "ErrorMessages",
    "APIError",
    "ApplicationError",
    "ResourceNotFoundError",
    "register_api_exception_handlers",
]
