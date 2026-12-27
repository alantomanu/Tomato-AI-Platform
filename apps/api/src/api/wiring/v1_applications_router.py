"""Applications (client credentials) routes — DB and infrastructure composition."""

from __future__ import annotations

import secrets
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from infrastructure.database.models import ApiApplication
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.api.v1.applications.client_id import build_registered_client_id
from api.database.session import get_session
from api.security.api_client_secret import hash_client_secret
from api.security.ephemeral_token_store import (
    get_ephemeral_owner,
    mark_ephemeral_jti_revoked,
)
from api.wiring.applications_auth_dependencies import (
    ApplicationsCaller,
    require_applications_caller_or_browser_admin,
)
from api.wiring.bootstrap_route_dependencies import BootstrapContainerDep
from api.wiring.ephemeral_application_tokens import mint_ephemeral_for_application


class RegisterApplicationBody(BaseModel):
    display_name: str = Field(min_length=1, max_length=255)
    allowed_scopes: list[str] | None = None


class RegisterApplicationResponse(BaseModel):
    id: str
    tenant_id: str
    client_id: str
    client_secret: str
    allowed_scopes: list[str]
    message: str


class ApplicationStatusBody(BaseModel):
    status: Literal["active", "inactive"]


class EphemeralMintBody(BaseModel):
    expires_in: int = Field(default=300, ge=60, le=3600)
    scope: str | None = None


class EphemeralMintResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    scope: str
    jti: str


class EphemeralRevokeBody(BaseModel):
    jti: str = Field(min_length=8, max_length=128)


def create_applications_router() -> APIRouter:
    router = APIRouter(prefix="/applications", tags=["applications"])

    @router.post(
        "",
        response_model=RegisterApplicationResponse,
        status_code=status.HTTP_201_CREATED,
        summary="Register an application (machine Bearer with api:applications:register or admin session)",
    )
    async def register_application(
        body: RegisterApplicationBody,
        caller: Annotated[ApplicationsCaller, Depends(require_applications_caller_or_browser_admin)],
        container: BootstrapContainerDep,
        db: AsyncSession = Depends(get_session),
    ) -> RegisterApplicationResponse:
        tenant_id = caller.tenant_id

        client_id = build_registered_client_id(body.display_name)
        raw_secret = f"fsdpsec_{secrets.token_urlsafe(24)}"
        salt, secret_hash = hash_client_secret(raw_secret)
        bootstrap_id = (container.settings.initial_application_client_id or "").strip()
        if bootstrap_id and caller.app_client_id == bootstrap_id:
            scopes = ["api:read"]
        else:
            scopes = body.allowed_scopes if body.allowed_scopes else ["api:read"]

        row = ApiApplication(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            display_name=body.display_name.strip(),
            client_id=client_id,
            client_secret_salt=salt,
            client_secret_hash=secret_hash,
            allowed_scopes=scopes,
            status="active",
        )
        db.add(row)
        await db.commit()

        return RegisterApplicationResponse(
            id=str(row.id),
            tenant_id=str(tenant_id),
            client_id=client_id,
            client_secret=raw_secret,
            allowed_scopes=list(scopes),
            message=(
                "Store the client secret securely; it cannot be retrieved again. "
                "Use POST /auth/oauth/token with grant_type=client_credentials to obtain JWTs."
            ),
        )

    @router.get(
        "",
        summary="List applications for your tenant",
    )
    async def list_applications(
        caller: Annotated[ApplicationsCaller, Depends(require_applications_caller_or_browser_admin)],
        db: AsyncSession = Depends(get_session),
    ) -> dict[str, object]:
        tenant_id = caller.tenant_id

        result = await db.execute(
            select(ApiApplication)
            .where(ApiApplication.tenant_id == tenant_id)
            .order_by(ApiApplication.created_at.desc())
        )
        rows = result.scalars().all()
        return {
            "applications": [
                {
                    "id": str(r.id),
                    "display_name": r.display_name,
                    "client_id": r.client_id,
                    "allowed_scopes": list(r.allowed_scopes or []),
                    "status": r.status,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
        }

    @router.post(
        "/ephemeral-tokens/revoke",
        status_code=status.HTTP_204_NO_CONTENT,
        summary="Revoke an ephemeral token by jti for an application in your tenant",
    )
    async def revoke_ephemeral_token(
        body: EphemeralRevokeBody,
        caller: Annotated[ApplicationsCaller, Depends(require_applications_caller_or_browser_admin)],
        container: BootstrapContainerDep,
        db: AsyncSession = Depends(get_session),
    ) -> None:
        jti = body.jti.strip()
        owner_client_id = await get_ephemeral_owner(jti)
        if owner_client_id is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown jti")
        row = await db.scalar(
            select(ApiApplication).where(
                ApiApplication.client_id == owner_client_id,
                ApiApplication.tenant_id == caller.tenant_id,
            )
        )
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown jti")
        bootstrap_id = (container.settings.initial_application_client_id or "").strip()
        is_bootstrap = bool(bootstrap_id) and caller.app_client_id == bootstrap_id
        if not is_bootstrap and caller.app_client_id != owner_client_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bearer may only revoke ephemeral tokens minted for its own client_id",
            )
        await mark_ephemeral_jti_revoked(jti, 86400)

    @router.patch(
        "/{application_id}/status",
        summary="Activate or deactivate an application",
    )
    async def patch_application_status(
        application_id: uuid.UUID,
        body: ApplicationStatusBody,
        caller: Annotated[ApplicationsCaller, Depends(require_applications_caller_or_browser_admin)],
        db: AsyncSession = Depends(get_session),
    ) -> dict[str, str]:
        row = await db.get(ApiApplication, application_id)
        if row is None or row.tenant_id != caller.tenant_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
        row.status = body.status
        await db.commit()
        return {"id": str(row.id), "status": row.status}

    @router.delete(
        "/{application_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        summary="Permanently delete an application for your tenant",
    )
    async def delete_application(
        application_id: uuid.UUID,
        caller: Annotated[ApplicationsCaller, Depends(require_applications_caller_or_browser_admin)],
        container: BootstrapContainerDep,
        db: AsyncSession = Depends(get_session),
    ) -> None:
        row = await db.get(ApiApplication, application_id)
        if row is None or row.tenant_id != caller.tenant_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
        bootstrap_id = (container.settings.initial_application_client_id or "").strip()
        if bootstrap_id and row.client_id == bootstrap_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "The configured bootstrap application cannot be deleted here. "
                    "Remove or change API_INITIAL_APPLICATION_* and restart if you must retire it."
                ),
            )
        await db.delete(row)
        await db.commit()

    @router.post(
        "/{application_id}/ephemeral-tokens",
        response_model=EphemeralMintResponse,
        summary="Mint a short-lived browser JWT for this application (tenant admin machine JWT or that app's client_id)",
    )
    async def mint_ephemeral_for_app_row(
        application_id: uuid.UUID,
        body: EphemeralMintBody,
        caller: Annotated[ApplicationsCaller, Depends(require_applications_caller_or_browser_admin)],
        container: BootstrapContainerDep,
        db: AsyncSession = Depends(get_session),
    ) -> EphemeralMintResponse:
        row = await db.get(ApiApplication, application_id)
        if row is None or row.tenant_id != caller.tenant_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
        if row.status != "active":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Application is inactive")
        bootstrap_id = (container.settings.initial_application_client_id or "").strip()
        is_bootstrap = bool(bootstrap_id) and caller.app_client_id == bootstrap_id
        if not is_bootstrap and caller.app_client_id != row.client_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bearer must be this application's client_id, or the env bootstrap client_id",
            )
        try:
            access, exp_in, scope_joined, jti = await mint_ephemeral_for_application(
                row=row,
                token_service=container.token_service,
                expires_in_seconds=body.expires_in,
                scope_param=body.scope,
            )
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e),
            ) from e
        return EphemeralMintResponse(
            access_token=access,
            expires_in=exp_in,
            scope=scope_joined,
            jti=jti,
        )

    return router
