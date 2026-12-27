"""
Interfaces for application layer dependencies.

These interfaces define contracts that infrastructure must implement.
The application layer depends on these abstractions, not concrete implementations.
"""

from application.interfaces.gateways import IEventPublisher, IFileStorageService
from application.interfaces.repositories import IPlatformUserRepository

__all__ = [
    "IPlatformUserRepository",
    "IEventPublisher",
    "IFileStorageService",
]
