"""Authentication-specific domain errors."""

from domain.errors.base import DomainError


class AuthenticationError(DomainError):
    """Base class for authentication-related domain errors."""

    def __init__(self, message: str, code: str = "AUTH_ERROR") -> None:
        """Initialize authentication error."""
        super().__init__(message=message, code=code)


class InvalidTokenError(AuthenticationError):
    """Raised when a magic link token is invalid."""

    def __init__(self, reason: str = "Token is invalid") -> None:
        """Initialize invalid token error."""
        super().__init__(message=reason, code="INVALID_TOKEN")


class ExpiredTokenError(AuthenticationError):
    """Raised when a magic link token has expired."""

    def __init__(self) -> None:
        """Initialize expired token error."""
        super().__init__(message="Token has expired", code="EXPIRED_TOKEN")


class TokenAlreadyUsedError(AuthenticationError):
    """Raised when attempting to use a token that has already been used."""

    def __init__(self) -> None:
        """Initialize token already used error."""
        super().__init__(message="Token has already been used", code="TOKEN_ALREADY_USED")


class SessionNotFoundError(AuthenticationError):
    """Raised when a session cannot be found."""

    def __init__(self, session_id: str) -> None:
        """Initialize session not found error."""
        super().__init__(
            message=f"Session not found: {session_id}",
            code="SESSION_NOT_FOUND"
        )


class SessionInvalidError(AuthenticationError):
    """Raised when a session is invalid or has been revoked."""

    def __init__(self, reason: str = "Session is invalid") -> None:
        """Initialize session invalid error."""
        super().__init__(message=reason, code="SESSION_INVALID")


class SessionExpiredError(AuthenticationError):
    """Raised when a session has expired."""

    def __init__(self) -> None:
        """Initialize session expired error."""
        super().__init__(message="Session has expired", code="SESSION_EXPIRED")


class SessionRevokedError(AuthenticationError):
    """Raised when attempting to use a revoked session."""

    def __init__(self) -> None:
        """Initialize session revoked error."""
        super().__init__(message="Session has been revoked", code="SESSION_REVOKED")


class UnauthorizedError(AuthenticationError):
    """Raised when user is not authorized to perform an action."""

    def __init__(self, reason: str = "Unauthorized") -> None:
        """Initialize unauthorized error."""
        super().__init__(message=reason, code="UNAUTHORIZED")


class FacialLoginNotRecognizedError(AuthenticationError):
    """Raised when face login cannot match an active enrolled account."""

    def __init__(self) -> None:
        super().__init__(
            message="Face not matched to an enrolled account",
            code="FACIAL_LOGIN_NOT_RECOGNIZED",
        )


class InsufficientPermissionsError(AuthenticationError):
    """Raised when user lacks required permissions for an action."""

    def __init__(self, required_role: str) -> None:
        """Initialize insufficient permissions error."""
        super().__init__(
            message=f"Insufficient permissions. Required role: {required_role}",
            code="INSUFFICIENT_PERMISSIONS"
        )


class RefreshTokenInvalidError(AuthenticationError):
    """Raised when refresh token is invalid."""

    def __init__(self, reason: str = "Refresh token is invalid") -> None:
        """Initialize refresh token invalid error."""
        super().__init__(message=reason, code="REFRESH_TOKEN_INVALID")


class RefreshTokenReplayError(AuthenticationError):
    """Raised when refresh token replay is detected."""

    def __init__(self) -> None:
        """Initialize refresh token replay error."""
        super().__init__(
            message="Refresh token replay detected. Session has been revoked.",
            code="REFRESH_TOKEN_REPLAY"
        )


class DeviceContextMismatchError(AuthenticationError):
    """Raised when device/session context doesn't match."""

    def __init__(self, reason: str = "Device context mismatch detected") -> None:
        """Initialize device context mismatch error."""
        super().__init__(message=reason, code="DEVICE_CONTEXT_MISMATCH")


class SuspiciousSessionError(AuthenticationError):
    """Raised when session is marked suspicious."""

    def __init__(self) -> None:
        """Initialize suspicious session error."""
        super().__init__(
            message="Session marked as suspicious and has been revoked",
            code="SUSPICIOUS_SESSION"
        )
