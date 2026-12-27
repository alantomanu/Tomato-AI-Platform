"""Public invitation / registration domain failures (no HTTP status codes)."""

from __future__ import annotations

from domain.errors.base import DomainError

# Stable reason codes — map to HTTP status in the API layer only.
INVITATION_NOT_FOUND = "public_invitation.invitation_not_found"
PORTRAIT_STORAGE_MISCONFIGURED = "public_invitation.portrait_storage_misconfigured"
PORTRAIT_PROMOTION_FAILED = "public_invitation.portrait_promotion_failed"
INVALID_OR_EXPIRED_TOKEN = "public_invitation.invalid_or_expired_token"
INVITATION_NOT_VALID = "public_invitation.invitation_not_valid"
EMAIL_ALREADY_EXISTS = "public_invitation.email_already_exists"
INVITATION_EMAIL_MISMATCH = "public_invitation.invitation_email_mismatch"
NAME_REQUIRED = "public_invitation.name_required"
REREGISTRATION_INVALID = "public_invitation.reregistration_invalid"
INVALID_INVITATION_TOKEN = "public_invitation.invalid_invitation_token"
INVITATION_NO_LONGER_VALID = "public_invitation.invitation_no_longer_valid"
IMAGE_TOO_LARGE = "public_invitation.image_too_large"
NON_JPEG_IMAGE = "public_invitation.non_jpeg_image"
PORTRAIT_STORAGE_UNAVAILABLE = "public_invitation.portrait_storage_unavailable"
PORTRAIT_STORE_FAILED = "public_invitation.portrait_store_failed"


class PublicInvitationDomainError(DomainError):
    """Business rule or state violation for public invitation registration."""

    def __init__(self, message: str, *, reason_code: str) -> None:
        super().__init__(message, code=reason_code)
