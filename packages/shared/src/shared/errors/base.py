"""
Base error classes for different architectural layers.

Provides a hierarchy of exceptions that align with Clean Architecture layers.
"""

from typing import Any


class DomainError(Exception):
    """
    Base exception for domain layer errors.

    Domain errors represent violations of business rules or invariants.
    They should not contain infrastructure or framework-specific details.

    Example:
        class InvalidReadinessScore(DomainError):
            def __init__(self, score: float) -> None:
                super().__init__(f"Readiness score must be between 0 and 100, got {score}")
    """

    def __init__(self, message: str, code: str | None = None, **kwargs: Any) -> None:
        """
        Initialize domain error.

        Args:
            message: Human-readable error message
            code: Optional error code for programmatic handling
            **kwargs: Additional context data
        """
        super().__init__(message)
        self.message = message
        self.code = code
        self.context = kwargs


class ApplicationError(Exception):
    """
    Base exception for application layer errors.

    Application errors represent failures in use case execution or
    orchestration logic. They may wrap domain or infrastructure errors.

    Example:
        class PlatformUserEnrollmentFailed(ApplicationError):
            def __init__(self, platform_user_id: str, reason: str) -> None:
                super().__init__(
                    f"Failed to enroll platform_user {platform_user_id}: {reason}",
                    code="ENROLLMENT_FAILED"
                )
    """

    def __init__(self, message: str, code: str | None = None, **kwargs: Any) -> None:
        """
        Initialize application error.

        Args:
            message: Human-readable error message
            code: Optional error code for programmatic handling
            **kwargs: Additional context data
        """
        super().__init__(message)
        self.message = message
        self.code = code
        self.context = kwargs


class InfrastructureError(Exception):
    """
    Base exception for infrastructure layer errors.

    Infrastructure errors represent failures in technical concerns like
    database access, external API calls, or file system operations.

    Example:
        class DatabaseConnectionError(InfrastructureError):
            def __init__(self, database: str) -> None:
                super().__init__(
                    f"Failed to connect to database: {database}",
                    code="DB_CONNECTION_FAILED"
                )
    """

    def __init__(self, message: str, code: str | None = None, **kwargs: Any) -> None:
        """
        Initialize infrastructure error.

        Args:
            message: Human-readable error message
            code: Optional error code for programmatic handling
            **kwargs: Additional context data
        """
        super().__init__(message)
        self.message = message
        self.code = code
        self.context = kwargs
