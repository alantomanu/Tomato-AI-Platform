"""Public invitation registration — rules shared by application use cases."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol

from domain.errors.public_invitation import (
    EMAIL_ALREADY_EXISTS,
    INVITATION_EMAIL_MISMATCH,
    INVITATION_NOT_VALID,
    NAME_REQUIRED,
    REREGISTRATION_INVALID,
    PublicInvitationDomainError,
)
from domain.platform_roles import role_keys_from_invitation_fields


class PublicInvitationRoleSource(Protocol):
    """Duck-typed invitation row with role fields (ORM or DTO)."""

    roles_json: object
    role_single: object


def public_invitation_role_keys(rec: PublicInvitationRoleSource) -> list[str]:
    return role_keys_from_invitation_fields(rec.roles_json, rec.role_single)


class PublicInvitationDetailSource(Protocol):
    email: str
    status: str
    expires_at: datetime
    roles_json: object
    role_single: object


def public_invitation_detail_view(*, rec: PublicInvitationDetailSource, now: datetime) -> dict[str, Any]:
    keys = public_invitation_role_keys(rec)
    display_role = ", ".join(keys) if len(keys) > 1 else keys[0]
    is_expired = rec.expires_at < now
    is_valid = rec.status == "pending" and not is_expired
    return {
        "email": rec.email,
        "role": display_role,
        "status": rec.status,
        "expires_at": rec.expires_at.isoformat(),
        "is_valid": is_valid,
        "is_expired": is_expired,
    }


def assert_public_invitation_accept_window(*, status: str, expires_at: datetime, now: datetime) -> None:
    if status != "pending":
        raise PublicInvitationDomainError(
            "This invitation has expired or is no longer valid",
            reason_code=INVITATION_NOT_VALID,
        )
    if expires_at < now:
        raise PublicInvitationDomainError(
            "This invitation has expired or is no longer valid",
            reason_code=INVITATION_NOT_VALID,
        )


def parse_reregistration_intent(metadata: object) -> tuple[bool, str | None]:
    if not isinstance(metadata, dict):
        return False, None
    if metadata.get("purpose") != "reregistration":
        return False, None
    existing = metadata.get("existing_user_id")
    if not existing:
        return False, None
    return True, str(existing)


def require_non_blank_registrant_name(name: str) -> str:
    stripped = name.strip()
    if not stripped:
        raise PublicInvitationDomainError("Name is required.", reason_code=NAME_REQUIRED)
    return stripped


def assert_accept_reregistration_targets_same_user(
    *,
    existing_user_id: object,
    metadata_existing_user_id: str | None,
) -> None:
    if metadata_existing_user_id is None or str(existing_user_id) != str(metadata_existing_user_id):
        raise PublicInvitationDomainError(
            "This invitation does not match the account for this email.",
            reason_code=INVITATION_EMAIL_MISMATCH,
        )


def assert_new_invitee_not_reregistration_link(*, rereg: bool) -> None:
    if rereg:
        raise PublicInvitationDomainError(
            "This reregistration link is no longer valid for your account.",
            reason_code=REREGISTRATION_INVALID,
        )


def assert_no_duplicate_email_without_reregistration(
    *,
    email: str,
    existing_user_id: object | None,
    rereg: bool,
) -> None:
    if existing_user_id is not None and not rereg:
        raise PublicInvitationDomainError(
            f"User with email {email} already exists",
            reason_code=EMAIL_ALREADY_EXISTS,
        )
