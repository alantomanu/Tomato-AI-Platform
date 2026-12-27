"""API routes for invitation management."""

from datetime import datetime

from application.use_cases.commands.create_invitation import (
    CreateInvitationCommand,
    CreateInvitationUseCase,
)
from application.use_cases.commands.revoke_invitation import (
    RevokeInvitationCommand,
    RevokeInvitationUseCase,
)
from domain.entities.invitation import InvitationStatus, InviteeRole
from domain.repositories.invitation_repository import InvitationRepository
from domain.value_objects.identifiers import PlatformUserId
from fastapi import APIRouter, Depends, HTTPException, status
from infrastructure.adapters.invitation import resolve_invitation_accept_base_url
from pydantic import BaseModel, EmailStr

from api.config.settings import BackendAPISettings
from api.wiring.cookie_auth_dependencies import CurrentPlatformUser
from api.wiring.invitation_route_dependencies import (
    get_api_settings,
    get_create_invitation_use_case,
    get_invitation_repository,
    get_revoke_invitation_use_case,
)
from api.wiring.v1_session_auth_dependencies import require_admin

router = APIRouter(prefix="/invitations", tags=["invitations"])


class CreateInvitationRequest(BaseModel):
    """Request to create an invitation."""

    email: EmailStr
    role: str = "member"
    expires_in_days: int = 7
    metadata: dict[str, str] = {}


class CreateInvitationResponse(BaseModel):
    """Response for invitation creation."""

    invitation_id: str
    email: str
    token: str
    expires_at: datetime
    invitation_url: str


class RevokeInvitationRequest(BaseModel):
    """Request to revoke an invitation."""

    reason: str | None = None


class RevokeInvitationResponse(BaseModel):
    """Response for invitation revocation."""

    invitation_id: str
    email: str
    revoked_at: datetime


class InvitationListResponse(BaseModel):
    """Response for invitation listing."""

    invitations: list[dict]
    total: int


@router.post("", response_model=CreateInvitationResponse, dependencies=[Depends(require_admin)])
async def create_invitation(
    request_data: CreateInvitationRequest,
    current_platform_user: CurrentPlatformUser,
    settings: BackendAPISettings = Depends(get_api_settings),
    use_case: CreateInvitationUseCase = Depends(get_create_invitation_use_case),
) -> CreateInvitationResponse:
    """
    Create a new invitation.

    **Admin only**

    Creates an invitation token and sends an email to the invitee.
    """
    try:
        role = InviteeRole(request_data.role)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role: {request_data.role}. Must be 'admin' or 'member'",
        )

    command = CreateInvitationCommand(
        email=request_data.email,
        role=role,
        invited_by=PlatformUserId(str(current_platform_user.id)),
        invited_by_role="admin",
        tenant_id=current_platform_user.tenant_id,
        expires_in_days=request_data.expires_in_days,
        metadata=request_data.metadata,
    )

    try:
        result = await use_case.execute(command, datetime.utcnow())
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    accept_base = resolve_invitation_accept_base_url(settings.auth, [request_data.role])
    invitation_url = f"{accept_base.rstrip('/')}?token={result.token}"

    return CreateInvitationResponse(
        invitation_id=result.invitation_id,
        email=result.email,
        token=result.token,
        expires_at=result.expires_at,
        invitation_url=invitation_url,
    )


@router.post(
    "/{invitation_id}/revoke",
    response_model=RevokeInvitationResponse,
    dependencies=[Depends(require_admin)],
)
async def revoke_invitation(
    invitation_id: str,
    request_data: RevokeInvitationRequest,
    current_platform_user: CurrentPlatformUser,
    use_case: RevokeInvitationUseCase = Depends(get_revoke_invitation_use_case),
) -> RevokeInvitationResponse:
    """
    Revoke an invitation.

    **Admin only**

    Prevents the invitation from being accepted.
    """
    command = RevokeInvitationCommand(
        invitation_id=invitation_id,
        revoked_by=PlatformUserId(str(current_platform_user.id)),
        revoked_by_role="admin",
        reason=request_data.reason,
    )

    try:
        result = await use_case.execute(command, datetime.utcnow())
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

    return RevokeInvitationResponse(
        invitation_id=result.invitation_id,
        email=result.email,
        revoked_at=result.revoked_at,
    )


@router.get("", response_model=InvitationListResponse, dependencies=[Depends(require_admin)])
async def list_invitations(
    invitation_repo: InvitationRepository = Depends(get_invitation_repository),
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> InvitationListResponse:
    """
    List invitations.

    **Admin only**

    Filters by status if provided.
    """
    if status_filter:
        try:
            st = InvitationStatus(status_filter)
            invitations = await invitation_repo.find_by_status(st, limit=limit, offset=offset)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}",
            )
    else:
        invitations = []

    invitation_dicts = [
        {
            "id": str(inv.id),
            "email": inv.email,
            "role": inv.role.value,
            "status": inv.status.value,
            "invited_by": str(inv.invited_by),
            "created_at": inv.created_at.isoformat(),
            "expires_at": inv.expires_at.isoformat(),
            "accepted_at": inv.accepted_at.isoformat() if inv.accepted_at else None,
        }
        for inv in invitations
    ]

    return InvitationListResponse(
        invitations=invitation_dicts,
        total=len(invitation_dicts),
    )
