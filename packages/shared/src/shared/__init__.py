"""
Shared foundational primitives for PlatformUser Readiness Platform.

This package provides framework-agnostic, provider-agnostic primitives
that can be safely reused across domain, application, and infrastructure layers.
"""

from shared.errors.base import ApplicationError, DomainError, InfrastructureError
from shared.primitives.identifier import Identifier
from shared.primitives.result import Failure, Result, Success
from shared.primitives.value_object import ValueObject

__all__ = [
    # Result types
    "Result",
    "Success",
    "Failure",
    # Base primitives
    "Identifier",
    "ValueObject",
    # Error abstractions
    "DomainError",
    "ApplicationError",
    "InfrastructureError",
]

__version__ = "0.1.0"
