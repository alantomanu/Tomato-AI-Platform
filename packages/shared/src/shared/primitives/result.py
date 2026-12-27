"""
Result type for explicit success/failure handling.

Provides a type-safe way to handle operations that can succeed or fail,
avoiding exceptions for expected failure cases.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")
E = TypeVar("E")
U = TypeVar("U")


@dataclass(frozen=True)
class Success(Generic[T]):
    """Represents a successful operation result."""

    value: T

    def is_success(self) -> bool:
        """Check if result is a success."""
        return True

    def is_failure(self) -> bool:
        """Check if result is a failure."""
        return False

    def map(self, func: Callable[[T], U]) -> "Success[U]":
        """Transform the success value using the provided function."""
        return Success(func(self.value))

    def map_error(self, func: Callable[[E], E]) -> "Success[T]":
        """No-op for Success, returns self."""
        return self

    def unwrap(self) -> T:
        """Get the success value."""
        return self.value

    def unwrap_or(self, default: T) -> T:
        """Get the success value, ignoring default."""
        return self.value

    def unwrap_or_else(self, func: Callable[[E], T]) -> T:
        """Get the success value, ignoring the function."""
        return self.value


@dataclass(frozen=True)
class Failure(Generic[E]):
    """Represents a failed operation result."""

    error: E

    def is_success(self) -> bool:
        """Check if result is a success."""
        return False

    def is_failure(self) -> bool:
        """Check if result is a failure."""
        return True

    def map(self, func: Callable[[T], U]) -> "Failure[E]":
        """No-op for Failure, returns self."""
        return self

    def map_error(self, func: Callable[[E], U]) -> "Failure[U]":
        """Transform the error value using the provided function."""
        return Failure(func(self.error))

    def unwrap(self) -> T:
        """Raise ValueError since this is a failure."""
        raise ValueError(f"Called unwrap on Failure: {self.error}")

    def unwrap_or(self, default: T) -> T:
        """Return the default value since this is a failure."""
        return default

    def unwrap_or_else(self, func: Callable[[E], T]) -> T:
        """Compute a value from the error using the provided function."""
        return func(self.error)


# Union type for Result
Result = Success[T] | Failure[E]
