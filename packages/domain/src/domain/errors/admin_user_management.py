"""Admin user and invitation management domain failures (no HTTP status codes)."""

from __future__ import annotations

from domain.errors.base import DomainError

INVALID_ROLES = "admin_user_management.invalid_roles"
INVALID_USER_ID = "admin_user_management.invalid_user_id"
CANNOT_CHANGE_OWN_ROLES = "admin_user_management.cannot_change_own_roles"
USER_NOT_FOUND = "admin_user_management.user_not_found"
INVALID_ROLE_ASSIGNMENT = "admin_user_management.invalid_role_assignment"
CANNOT_DELETE_OWN_ACCOUNT = "admin_user_management.cannot_delete_own_account"
CANNOT_DELETE_LAST_SUPER_ADMIN = "admin_user_management.cannot_delete_last_super_admin"
EMAIL_USER_EXISTS = "admin_user_management.email_user_exists"
EMAIL_PENDING_INVITATION = "admin_user_management.email_pending_invitation"
INVITATION_NOT_FOUND = "admin_user_management.invitation_not_found"
INVITATION_NOT_PENDING_EDIT = "admin_user_management.invitation_not_pending_edit"
INVITATION_NOT_PENDING_RESEND = "admin_user_management.invitation_not_pending_resend"
INVITATION_NOT_PENDING_CANCEL = "admin_user_management.invitation_not_pending_cancel"


class AdminUserManagementDomainError(DomainError):
    """Invariant or state violation for admin user / invitation management."""

    def __init__(self, message: str, *, reason_code: str) -> None:
        super().__init__(message, code=reason_code)
