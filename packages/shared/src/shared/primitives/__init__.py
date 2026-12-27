"""Base primitives for value objects, identifiers, and result types."""

from shared.primitives.identifier import Identifier
from shared.primitives.result import Failure, Result, Success
from shared.primitives.value_object import ValueObject

__all__ = [
    "Result",
    "Success",
    "Failure",
    "Identifier",
    "ValueObject",
]
