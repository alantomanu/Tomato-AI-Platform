"""Map :class:`domain.errors.public_invitation.PublicInvitationDomainError` to HTTP responses."""

from __future__ import annotations

from domain.errors.public_invitation import (
    EMAIL_ALREADY_EXISTS,
    IMAGE_TOO_LARGE,
    INVALID_INVITATION_TOKEN,
    INVALID_OR_EXPIRED_TOKEN,
    INVITATION_EMAIL_MISMATCH,
    INVITATION_NO_LONGER_VALID,
    INVITATION_NOT_FOUND,
    INVITATION_NOT_VALID,
    NAME_REQUIRED,
    NON_JPEG_IMAGE,
    PORTRAIT_PROMOTION_FAILED,
    PORTRAIT_STORAGE_MISCONFIGURED,
    PORTRAIT_STORAGE_UNAVAILABLE,
    PORTRAIT_STORE_FAILED,
    REREGISTRATION_INVALID,
    PublicInvitationDomainError,
)
from fastapi import HTTPException, status

_REASON_TO_STATUS: dict[str, int] = {
    INVITATION_NOT_FOUND: status.HTTP_404_NOT_FOUND,
    IMAGE_TOO_LARGE: status.HTTP_413_CONTENT_TOO_LARGE,
    PORTRAIT_STORAGE_MISCONFIGURED: status.HTTP_503_SERVICE_UNAVAILABLE,
    PORTRAIT_PROMOTION_FAILED: status.HTTP_503_SERVICE_UNAVAILABLE,
    PORTRAIT_STORAGE_UNAVAILABLE: status.HTTP_503_SERVICE_UNAVAILABLE,
    PORTRAIT_STORE_FAILED: status.HTTP_503_SERVICE_UNAVAILABLE,
    INVALID_OR_EXPIRED_TOKEN: status.HTTP_400_BAD_REQUEST,
    INVITATION_NOT_VALID: status.HTTP_400_BAD_REQUEST,
    EMAIL_ALREADY_EXISTS: status.HTTP_400_BAD_REQUEST,
    INVITATION_EMAIL_MISMATCH: status.HTTP_400_BAD_REQUEST,
    NAME_REQUIRED: status.HTTP_400_BAD_REQUEST,
    REREGISTRATION_INVALID: status.HTTP_400_BAD_REQUEST,
    INVALID_INVITATION_TOKEN: status.HTTP_400_BAD_REQUEST,
    INVITATION_NO_LONGER_VALID: status.HTTP_400_BAD_REQUEST,
    NON_JPEG_IMAGE: status.HTTP_400_BAD_REQUEST,
}


def public_invitation_to_http_exception(exc: PublicInvitationDomainError) -> HTTPException:
    """Translate a domain failure into the same HTTP semantics the routes used previously."""
    code = exc.code or ""
    http_status = _REASON_TO_STATUS.get(code, status.HTTP_400_BAD_REQUEST)
    return HTTPException(status_code=http_status, detail=exc.message)
