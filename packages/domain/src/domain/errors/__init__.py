"""Domain-specific errors for PlatformUser Readiness Platform."""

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
from domain.errors.base import DomainError

__all__ = [
    "DomainError",
    "AuthenticationError",
    "InvalidTokenError",
    "ExpiredTokenError",
    "TokenAlreadyUsedError",
    "SessionNotFoundError",
    "SessionInvalidError",
    "SessionExpiredError",
    "SessionRevokedError",
    "UnauthorizedError",
    "FacialLoginNotRecognizedError",
    "InsufficientPermissionsError",
]
