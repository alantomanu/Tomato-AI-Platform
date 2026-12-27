"""
Base Identifier class for domain entity identifiers.

Provides a type-safe wrapper for entity IDs with value equality semantics.
"""

from abc import ABC
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Identifier(ABC):
    """
    Base class for entity identifiers.

    Identifiers are immutable value objects that uniquely identify domain entities.
    Subclasses should be frozen dataclasses with a single value field.

    Example:
        @dataclass(frozen=True)
        class PlatformUserId(Identifier):
            value: str

        platform_user_id = PlatformUserId(value="fac_12345")
    """

    value: Any

    def __str__(self) -> str:
        """Return string representation of the identifier."""
        return str(self.value)

    def __repr__(self) -> str:
        """Return detailed representation of the identifier."""
        return f"{self.__class__.__name__}(value={self.value!r})"

    def __eq__(self, other: object) -> bool:
        """Compare identifiers by value."""
        if not isinstance(other, self.__class__):
            return False
        return self.value == other.value

    def __hash__(self) -> int:
        """Make identifier hashable."""
        return hash((self.__class__, self.value))
