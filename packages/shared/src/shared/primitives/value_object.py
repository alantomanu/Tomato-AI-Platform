"""
Base ValueObject class for domain value objects.

Value objects are immutable objects defined by their attributes rather than identity.
"""

from abc import ABC
from dataclasses import dataclass


@dataclass(frozen=True)
class ValueObject(ABC):
    """
    Base class for value objects in the domain.

    Value objects are immutable and defined by their attributes.
    Two value objects are equal if all their attributes are equal.

    Subclasses should be frozen dataclasses.

    Example:
        @dataclass(frozen=True)
        class EmailAddress(ValueObject):
            value: str

            def __post_init__(self) -> None:
                if "@" not in self.value:
                    raise ValueError("Invalid email address")

        email = EmailAddress(value="member@example.com")
    """

    def __eq__(self, other: object) -> bool:
        """Compare value objects by their attributes."""
        if not isinstance(other, self.__class__):
            return False
        return self.__dict__ == other.__dict__

    def __hash__(self) -> int:
        """Make value object hashable."""
        return hash((self.__class__, tuple(sorted(self.__dict__.items()))))

    def __repr__(self) -> str:
        """Return detailed representation of the value object."""
        attrs = ", ".join(f"{k}={v!r}" for k, v in self.__dict__.items())
        return f"{self.__class__.__name__}({attrs})"
