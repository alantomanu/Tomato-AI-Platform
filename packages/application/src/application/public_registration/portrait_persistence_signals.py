"""Map infrastructure portrait RuntimeError sentinels to domain errors (application layer only)."""

from __future__ import annotations

from domain.errors.public_invitation import (
    PORTRAIT_PROMOTION_FAILED,
    PORTRAIT_STORAGE_MISCONFIGURED,
    PORTRAIT_STORAGE_UNAVAILABLE,
    PORTRAIT_STORE_FAILED,
    PublicInvitationDomainError,
)

_SENTINEL_TO_DOMAIN: dict[str, tuple[str, str]] = {
    "PORTRAIT_MISCONFIGURED": (
        PORTRAIT_STORAGE_MISCONFIGURED,
        "Portrait storage is misconfigured. Contact support.",
    ),
    "PORTRAIT_PROMOTION_FAILED": (
        PORTRAIT_PROMOTION_FAILED,
        "Could not finalize your registration portrait. Try again or contact support.",
    ),
    "PORTRAIT_STORAGE_UNAVAILABLE": (
        PORTRAIT_STORAGE_UNAVAILABLE,
        "Portrait storage is unavailable",
    ),
    "PORTRAIT_STORE_FAILED": (
        PORTRAIT_STORE_FAILED,
        "Could not store portrait",
    ),
}


def raise_portrait_persistence_failure(exc: BaseException) -> None:
    """Re-raise as :class:`PublicInvitationDomainError` when ``exc`` is a known sentinel ``RuntimeError``."""
    if isinstance(exc, RuntimeError):
        key = str(exc)
        if key in _SENTINEL_TO_DOMAIN:
            reason_code, message = _SENTINEL_TO_DOMAIN[key]
            raise PublicInvitationDomainError(message, reason_code=reason_code) from exc
    raise exc
