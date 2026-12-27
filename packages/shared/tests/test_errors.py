"""Tests for error base classes."""

from shared.errors.base import ApplicationError, DomainError, InfrastructureError


class TestDomainError:
    """Test cases for DomainError."""

    def test_message_only(self) -> None:
        """Test creating DomainError with message only."""
        error = DomainError("Test error")
        assert error.message == "Test error"
        assert error.code is None
        assert error.context == {}

    def test_with_code(self) -> None:
        """Test creating DomainError with error code."""
        error = DomainError("Test error", code="TEST_ERROR")
        assert error.message == "Test error"
        assert error.code == "TEST_ERROR"

    def test_with_context(self) -> None:
        """Test creating DomainError with context data."""
        error = DomainError("Test error", entity="PlatformUser", id="123")
        assert error.context["entity"] == "PlatformUser"
        assert error.context["id"] == "123"

    def test_str_representation(self) -> None:
        """Test string representation of DomainError."""
        error = DomainError("Test error")
        assert str(error) == "Test error"


class TestApplicationError:
    """Test cases for ApplicationError."""

    def test_message_only(self) -> None:
        """Test creating ApplicationError with message only."""
        error = ApplicationError("Use case failed")
        assert error.message == "Use case failed"
        assert error.code is None
        assert error.context == {}

    def test_with_code(self) -> None:
        """Test creating ApplicationError with error code."""
        error = ApplicationError("Use case failed", code="UC_FAILED")
        assert error.message == "Use case failed"
        assert error.code == "UC_FAILED"

    def test_with_context(self) -> None:
        """Test creating ApplicationError with context data."""
        error = ApplicationError("Use case failed", use_case="EnrollPlatformUser")
        assert error.context["use_case"] == "EnrollPlatformUser"


class TestInfrastructureError:
    """Test cases for InfrastructureError."""

    def test_message_only(self) -> None:
        """Test creating InfrastructureError with message only."""
        error = InfrastructureError("Database connection failed")
        assert error.message == "Database connection failed"
        assert error.code is None
        assert error.context == {}

    def test_with_code(self) -> None:
        """Test creating InfrastructureError with error code."""
        error = InfrastructureError("Database connection failed", code="DB_ERROR")
        assert error.message == "Database connection failed"
        assert error.code == "DB_ERROR"

    def test_with_context(self) -> None:
        """Test creating InfrastructureError with context data."""
        error = InfrastructureError(
            "Database connection failed", database="postgres", host="localhost"
        )
        assert error.context["database"] == "postgres"
        assert error.context["host"] == "localhost"
