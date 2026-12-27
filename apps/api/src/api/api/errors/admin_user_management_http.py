"""Map :class:`domain.errors.admin_user_management.AdminUserManagementDomainError` to HTTP."""

from __future__ import annotations

from domain.errors.admin_user_management import (
    CANNOT_CHANGE_OWN_ROLES,
    CANNOT_DELETE_LAST_SUPER_ADMIN,
    CANNOT_DELETE_OWN_ACCOUNT,
    EMAIL_PENDING_INVITATION,
    EMAIL_USER_EXISTS,
    INVALID_ROLE_ASSIGNMENT,
    INVALID_ROLES,
    INVALID_USER_ID,
    INVITATION_NOT_FOUND,
    INVITATION_NOT_PENDING_CANCEL,
    INVITATION_NOT_PENDING_EDIT,
    INVITATION_NOT_PENDING_RESEND,
    USER_NOT_FOUND,
    AdminUserManagementDomainError,
)
from fastapi import HTTPException, status

_REASON_TO_STATUS: dict[str, int] = {
    INVALID_ROLES: status.HTTP_400_BAD_REQUEST,
    INVALID_USER_ID: status.HTTP_400_BAD_REQUEST,
    CANNOT_CHANGE_OWN_ROLES: status.HTTP_403_FORBIDDEN,
    USER_NOT_FOUND: status.HTTP_404_NOT_FOUND,
    INVALID_ROLE_ASSIGNMENT: status.HTTP_400_BAD_REQUEST,
    CANNOT_DELETE_OWN_ACCOUNT: status.HTTP_403_FORBIDDEN,
    CANNOT_DELETE_LAST_SUPER_ADMIN: status.HTTP_400_BAD_REQUEST,
    EMAIL_USER_EXISTS: status.HTTP_409_CONFLICT,
    EMAIL_PENDING_INVITATION: status.HTTP_409_CONFLICT,
    INVITATION_NOT_FOUND: status.HTTP_404_NOT_FOUND,
    INVITATION_NOT_PENDING_EDIT: status.HTTP_400_BAD_REQUEST,
    INVITATION_NOT_PENDING_RESEND: status.HTTP_400_BAD_REQUEST,
    INVITATION_NOT_PENDING_CANCEL: status.HTTP_400_BAD_REQUEST,
}


def admin_user_management_to_http_exception(exc: AdminUserManagementDomainError) -> HTTPException:
    code = exc.code or ""
    http_status = _REASON_TO_STATUS.get(code, status.HTTP_400_BAD_REQUEST)
    return HTTPException(status_code=http_status, detail=exc.message)
