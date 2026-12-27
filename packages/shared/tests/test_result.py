"""Tests for Result, Success, and Failure types."""

import pytest

from shared.primitives.result import Failure, Success


class TestSuccess:
    """Test cases for Success type."""

    def test_is_success(self) -> None:
        """Test that Success.is_success returns True."""
        result = Success(42)
        assert result.is_success()

    def test_is_not_failure(self) -> None:
        """Test that Success.is_failure returns False."""
        result = Success(42)
        assert not result.is_failure()

    def test_unwrap_returns_value(self) -> None:
        """Test that unwrap returns the success value."""
        result = Success(42)
        assert result.unwrap() == 42

    def test_unwrap_or_returns_value(self) -> None:
        """Test that unwrap_or returns the success value, ignoring default."""
        result = Success(42)
        assert result.unwrap_or(0) == 42

    def test_unwrap_or_else_returns_value(self) -> None:
        """Test that unwrap_or_else returns the success value, ignoring function."""
        result = Success(42)
        assert result.unwrap_or_else(lambda e: 0) == 42

    def test_map_transforms_value(self) -> None:
        """Test that map transforms the success value."""
        result = Success(42)
        mapped = result.map(lambda x: x * 2)
        assert mapped.unwrap() == 84

    def test_map_error_is_noop(self) -> None:
        """Test that map_error is a no-op for Success."""
        result = Success(42)
        mapped = result.map_error(lambda e: "transformed")
        assert mapped.unwrap() == 42


class TestFailure:
    """Test cases for Failure type."""

    def test_is_failure(self) -> None:
        """Test that Failure.is_failure returns True."""
        result: Failure[str] = Failure("error")
        assert result.is_failure()

    def test_is_not_success(self) -> None:
        """Test that Failure.is_success returns False."""
        result: Failure[str] = Failure("error")
        assert not result.is_success()

    def test_unwrap_raises(self) -> None:
        """Test that unwrap raises ValueError on Failure."""
        result: Failure[str] = Failure("error")
        with pytest.raises(ValueError, match="Called unwrap on Failure"):
            result.unwrap()

    def test_unwrap_or_returns_default(self) -> None:
        """Test that unwrap_or returns the default value."""
        result: Failure[str] = Failure("error")
        assert result.unwrap_or(0) == 0

    def test_unwrap_or_else_computes_value(self) -> None:
        """Test that unwrap_or_else computes value from error."""
        result: Failure[str] = Failure("error")
        assert result.unwrap_or_else(lambda e: len(e)) == 5

    def test_map_is_noop(self) -> None:
        """Test that map is a no-op for Failure."""
        result: Failure[str] = Failure("error")
        mapped = result.map(lambda x: x * 2)
        assert mapped.error == "error"

    def test_map_error_transforms_error(self) -> None:
        """Test that map_error transforms the error value."""
        result: Failure[str] = Failure("error")
        mapped = result.map_error(lambda e: e.upper())
        assert mapped.error == "ERROR"


class TestResultComposition:
    """Test cases for composing Result types."""

    def test_chaining_success_operations(self) -> None:
        """Test chaining multiple map operations on Success."""
        result = Success(10)
        final = result.map(lambda x: x * 2).map(lambda x: x + 5)
        assert final.unwrap() == 25

    def test_success_to_string(self) -> None:
        """Test converting Success value to string."""
        result = Success(42)
        string_result = result.map(str)
        assert string_result.unwrap() == "42"

    def test_failure_error_transformation(self) -> None:
        """Test transforming failure errors."""
        result: Failure[str] = Failure("error")
        enhanced = result.map_error(lambda e: f"Enhanced: {e}")
        assert enhanced.error == "Enhanced: error"
