"""Base error abstractions for different architectural layers."""

from shared.errors.base import ApplicationError, DomainError, InfrastructureError

__all__ = [
    "DomainError",
    "ApplicationError",
    "InfrastructureError",
]
