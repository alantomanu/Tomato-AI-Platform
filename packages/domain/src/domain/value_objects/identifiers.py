"""Strongly-typed identifiers for domain entities."""

from dataclasses import dataclass
from typing import Any
from uuid import uuid4


@dataclass(frozen=True)
class PlatformUserId:
    """Unique identifier for PlatformUser entities."""

    value: str

    def __post_init__(self) -> None:
        if not self.value or not isinstance(self.value, str):
            raise ValueError("PlatformUserId must be a non-empty string")
        if not self.value.strip():
            raise ValueError("PlatformUserId cannot be whitespace only")

    @staticmethod
    def generate() -> "PlatformUserId":
        return PlatformUserId(str(uuid4()))

    def __str__(self) -> str:
        return self.value

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, PlatformUserId):
            return False
        return self.value == other.value

    def __hash__(self) -> int:
        return hash(self.value)
