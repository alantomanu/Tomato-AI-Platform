"""Admin user and invitation management (invite-only, multi-role)."""

from __future__ import annotations

from typing import Annotated

from application.admin_user_management.schemas import (
    AdminInvitationListResponse,
    AdminInvitationRow,
    AdminUserListResponse,
    AdminUserRow,
    AssessmentDemoUserBody,
    CreateInvitationBody,
    CreateInvitationResponse,
    ReregisterInvitationBody,
    RolesBody,
    UserManagementSummaryResponse,
)
from application.use_cases.http_workflows import (
    AdminUserManagementDomainError,
    AdminUserManagementOperationsUseCase,
)
from fastapi import APIRouter, Depends, Query, status

from api.api.errors.admin_user_management_http import admin_user_management_to_http_exception
from api.wiring.admin_user_management_dependencies import (
    get_admin_user_management_operations_use_case,
)
from api.wiring.v1_session_auth_dependencies import require_admin

router = APIRouter(prefix="/admin", tags=["admin-user-management"])


@router.get("/user-management/summary", response_model=UserManagementSummaryResponse)
async def get_user_management_summary(
    _: dict[str, str] = Depends(require_admin),
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
) -> UserManagementSummaryResponse:
    try:
        return await workflow.get_user_management_summary()
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.get("/users", response_model=AdminUserListResponse)
async def list_users(
    _: dict[str, str] = Depends(require_admin),
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
    search: str | None = Query(default=None, max_length=200),
    role: str | None = Query(
        default=None,
        description="Filter: admin, member, super_admin, or omit for all",
    ),
) -> AdminUserListResponse:
    try:
        return await workflow.list_users(search=search, role=role)
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.patch("/users/{user_id}/assessment-demo", response_model=AdminUserRow)
async def set_assessment_demo_user(
    user_id: str,
    body: AssessmentDemoUserBody,
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
) -> AdminUserRow:
    try:
        return await workflow.set_assessment_demo_user(
            user_id=user_id,
            assessment_demo_user=body.assessment_demo_user,
        )
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.patch("/users/{user_id}/roles", response_model=AdminUserRow)
async def update_user_roles(
    user_id: str,
    body: RolesBody,
    session: Annotated[dict[str, str], Depends(require_admin)],
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
) -> AdminUserRow:
    try:
        return await workflow.update_user_roles(
            user_id=user_id,
            roles_raw=body.roles,
            session_user_id=session["user_id"],
        )
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    session: Annotated[dict[str, str], Depends(require_admin)],
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
) -> None:
    try:
        await workflow.delete_user(user_id=user_id, session_user_id=session["user_id"])
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.post(
    "/users/{user_id}/reregister-invitation",
    response_model=CreateInvitationResponse,
)
async def create_reregister_invitation(
    user_id: str,
    body: ReregisterInvitationBody,
    session: Annotated[dict[str, str], Depends(require_admin)],
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
) -> CreateInvitationResponse:
    try:
        return await workflow.create_reregister_invitation(
            user_id=user_id,
            body=body,
            session_user_id=session["user_id"],
        )
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.get("/invitations", response_model=AdminInvitationListResponse)
async def list_invitations(
    _: dict[str, str] = Depends(require_admin),
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
    status_filter: str = Query(default="pending"),
) -> AdminInvitationListResponse:
    try:
        return await workflow.list_invitations(status_filter=status_filter)
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.post("/invitations", response_model=CreateInvitationResponse)
async def create_invitation(
    body: CreateInvitationBody,
    session: Annotated[dict[str, str], Depends(require_admin)],
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
) -> CreateInvitationResponse:
    try:
        return await workflow.create_invitation(body=body, session_user_id=session["user_id"])
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.patch("/invitations/{invitation_id}/roles", response_model=AdminInvitationRow)
async def update_invitation_roles(
    invitation_id: str,
    body: RolesBody,
    _: dict[str, str] = Depends(require_admin),
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
) -> AdminInvitationRow:
    try:
        return await workflow.update_invitation_roles(
            invitation_id=invitation_id,
            roles_raw=body.roles,
        )
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.post("/invitations/{invitation_id}/resend", response_model=AdminInvitationRow)
async def resend_invitation(
    invitation_id: str,
    _: dict[str, str] = Depends(require_admin),
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
) -> AdminInvitationRow:
    try:
        return await workflow.resend_invitation(invitation_id=invitation_id)
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e


@router.post("/invitations/{invitation_id}/cancel", response_model=AdminInvitationRow)
async def cancel_invitation(
    invitation_id: str,
    session: Annotated[dict[str, str], Depends(require_admin)],
    workflow: AdminUserManagementOperationsUseCase = Depends(get_admin_user_management_operations_use_case),
) -> AdminInvitationRow:
    try:
        return await workflow.cancel_invitation(
            invitation_id=invitation_id,
            session_user_id=session["user_id"],
        )
    except AdminUserManagementDomainError as e:
        raise admin_user_management_to_http_exception(e) from e
