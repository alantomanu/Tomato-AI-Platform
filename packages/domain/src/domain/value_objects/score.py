"""Score and percentage value objects with validation."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Percentage:
    """Represents a percentage value between 0 and 100.

    Immutable and validated on creation.
    """

    value: float

    def __post_init__(self) -> None:
        """Validate percentage is within valid range."""
        if not isinstance(self.value, (int, float)):
            raise ValueError("Percentage value must be a number")
        if not 0 <= self.value <= 100:
            raise ValueError(f"Percentage must be between 0 and 100, got {self.value}")

    def as_decimal(self) -> float:
        """Convert to decimal representation (0.0 to 1.0)."""
        return self.value / 100.0

    def is_passing(self, passing_threshold: float = 60.0) -> bool:
        """Check if percentage meets passing threshold.

        Args:
            passing_threshold: Minimum percentage required to pass (default 60%)

        Returns:
            True if percentage meets or exceeds threshold
        """
        return self.value >= passing_threshold

    def __str__(self) -> str:
        return f"{self.value:.2f}%"

    def __float__(self) -> float:
        return self.value

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, Percentage):
            return False
        return abs(self.value - other.value) < 0.01  # Allow small floating point differences

    def __lt__(self, other: "Percentage") -> bool:
        if not isinstance(other, Percentage):
            raise TypeError("Can only compare Percentage with Percentage")
        return self.value < other.value

    def __le__(self, other: "Percentage") -> bool:
        if not isinstance(other, Percentage):
            raise TypeError("Can only compare Percentage with Percentage")
        return self.value <= other.value

    def __gt__(self, other: "Percentage") -> bool:
        if not isinstance(other, Percentage):
            raise TypeError("Can only compare Percentage with Percentage")
        return self.value > other.value

    def __ge__(self, other: "Percentage") -> bool:
        if not isinstance(other, Percentage):
            raise TypeError("Can only compare Percentage with Percentage")
        return self.value >= other.value


@dataclass(frozen=True)
class Score:
    """Represents a raw score with maximum possible score.

    Immutable and provides business logic for score calculations.
    """

    points: float
    max_points: float

    def __post_init__(self) -> None:
        """Validate score values."""
        if not isinstance(self.points, (int, float)):
            raise ValueError("Points must be a number")
        if not isinstance(self.max_points, (int, float)):
            raise ValueError("Max points must be a number")
        if self.max_points <= 0:
            raise ValueError("Max points must be positive")
        if self.points < 0:
            raise ValueError("Points cannot be negative")
        if self.points > self.max_points:
            raise ValueError(f"Points ({self.points}) cannot exceed max points ({self.max_points})")

    def as_percentage(self) -> Percentage:
        """Convert score to percentage."""
        if self.max_points == 0:
            return Percentage(0.0)
        percentage_value = (self.points / self.max_points) * 100
        return Percentage(percentage_value)

    def is_passing(self, passing_threshold: float = 60.0) -> bool:
        """Check if score meets passing threshold percentage.

        Args:
            passing_threshold: Minimum percentage required to pass (default 60%)

        Returns:
            True if score percentage meets or exceeds threshold
        """
        return self.as_percentage().is_passing(passing_threshold)

    def is_perfect(self) -> bool:
        """Check if score is a perfect score."""
        return abs(self.points - self.max_points) < 0.01

    def __str__(self) -> str:
        return f"{self.points}/{self.max_points} ({self.as_percentage()})"

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, Score):
            return False
        return (
            abs(self.points - other.points) < 0.01
            and abs(self.max_points - other.max_points) < 0.01
        )
