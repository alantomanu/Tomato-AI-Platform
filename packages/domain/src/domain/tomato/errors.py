"""Tomato domain errors."""

from __future__ import annotations

from domain.errors.base import DomainError


class TomatoDomainError(DomainError):
    """Base error for Tomato gateway rules."""


class TomatoValidationError(TomatoDomainError):
    """Request or configuration failed a domain invariant."""


class TomatoAuthenticationError(TomatoDomainError):
    """Tomato API key is missing, unknown, revoked, or belongs to an inactive team."""
