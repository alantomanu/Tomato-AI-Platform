"""Base domain exception (stdlib only; domain must not depend on other workspace packages)."""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """
    Base exception for domain-layer errors (business rule or invariant violations).

    Kept in-domain so ``packages/domain`` stays free of imports from ``shared``,
    ``application``, ``infrastructure``, or frameworks.
    """

    def __init__(self, message: str, code: str | None = None, **kwargs: Any) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.context = kwargs
