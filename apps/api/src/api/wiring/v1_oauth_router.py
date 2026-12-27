"""OAuth2-style token endpoint (client credentials) and ephemeral browser tokens."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from infrastructure.database.models import ApiApplication
from jwt.exceptions import DecodeError, ExpiredSignatureError, InvalidTokenError
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.database.session import get_session
from api.security.api_client_secret import verify_client_secret
from api.security.ephemeral_token_store import (
    get_ephemeral_owner,
    is_ephemeral_jti_revoked,
    mark_ephemeral_jti_revoked,
)
from api.wiring.bootstrap_route_dependencies import BootstrapContainerDep
from api.wiring.ephemeral_application_tokens import mint_ephemeral_for_application


class OAuthTokenRequest(BaseModel):
    grant_type: str = Field(description="Must be ``client_credentials`` for application tokens.")
    client_id: str
    client_secret: str
    scope: str | None = Field(
        default=None,
        description="Space-separated subset of the application's allowed scopes.",
    )


class OAuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    scope: str


class EphemeralMintJsonBody(BaseModel):
    expires_in: int = Field(default=300, ge=60, le=3600)
    scope: str | None = Field(
        default=None,
        description="Optional space-separated subset of the caller application's allowed scopes.",
    )


class EphemeralTokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    scope: str
    jti: str


class EphemeralRevokeBody(BaseModel):
    jti: str = Field(min_length=8, max_length=128)


def create_oauth_router() -> APIRouter:
    router = APIRouter(prefix="/auth/oauth", tags=["oauth"])

    @router.post(
        "/token",
        response_model=OAuthTokenResponse,
        summary="Issue a scoped JWT using client credentials",
    )
    async def oauth_token(
        body: OAuthTokenRequest,
        container: BootstrapContainerDep,
        db: AsyncSession = Depends(get_session),
    ) -> OAuthTokenResponse:
        if body.grant_type != "client_credentials":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported grant_type",
            )

        row = await db.scalar(select(ApiApplication).where(ApiApplication.client_id == body.client_id))
        if row is None or row.status != "active":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid client credentials",
            )

        if not verify_client_secret(body.client_secret, row.client_secret_salt, row.client_secret_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid client credentials",
            )

        allowed = [str(s) for s in (row.allowed_scopes or []) if isinstance(s, str)]
        if body.scope and body.scope.strip():
            requested = [s for s in body.scope.strip().split() if s]
            granted = [s for s in requested if s in allowed]
            if not granted:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Requested scopes are not allowed for this client",
                )
        else:
            granted = allowed

        expires_in = 3600
        token = container.token_service.generate_application_access_token(
            client_id=row.client_id,
            tenant_id=str(row.tenant_id),
            scopes=granted,
            expires_in_seconds=expires_in,
        )
        return OAuthTokenResponse(
            access_token=token,
            expires_in=expires_in,
            scope=" ".join(granted),
        )

    @router.post(
        "/ephemeral",
        response_model=EphemeralTokenResponse,
        summary="Mint a short-lived browser JWT (requires machine ``typ: app`` Bearer)",
    )
    async def oauth_ephemeral_mint(
        request: Request,
        body: EphemeralMintJsonBody,
        container: BootstrapContainerDep,
        db: AsyncSession = Depends(get_session),
    ) -> EphemeralTokenResponse:
        authz = request.headers.get("authorization") or ""
        if not authz.lower().startswith("bearer "):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
        token = authz.split(" ", 1)[1].strip()
        try:
            payload = container.token_service.decode_verified_token(token)
        except (DecodeError, ExpiredSignatureError, InvalidTokenError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired machine token",
            ) from None
        if payload.get("typ") != "app":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Machine application token required",
            )
        client_id = str(payload.get("sub", "")).strip()
        if not client_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid machine token")

        row = await db.scalar(select(ApiApplication).where(ApiApplication.client_id == client_id))
        if row is None or row.status != "active":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Application is inactive or unknown",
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
        return EphemeralTokenResponse(
            access_token=access,
            expires_in=exp_in,
            scope=scope_joined,
            jti=jti,
        )

    @router.post(
        "/ephemeral/revoke",
        status_code=status.HTTP_204_NO_CONTENT,
        summary="Revoke an ephemeral token by ``jti`` (requires machine ``typ: app`` Bearer)",
    )
    async def oauth_ephemeral_revoke(
        request: Request,
        body: EphemeralRevokeBody,
        container: BootstrapContainerDep,
    ) -> None:
        authz = request.headers.get("authorization") or ""
        if not authz.lower().startswith("bearer "):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
        token = authz.split(" ", 1)[1].strip()
        try:
            payload = container.token_service.decode_verified_token(token)
        except (DecodeError, ExpiredSignatureError, InvalidTokenError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired machine token",
            ) from None
        if payload.get("typ") != "app":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Machine application token required",
            )
        caller_cid = str(payload.get("sub", "")).strip()
        owner = await get_ephemeral_owner(body.jti.strip())
        if owner is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown jti")
        if owner != caller_cid:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="jti does not belong to caller")
        await mark_ephemeral_jti_revoked(body.jti.strip(), 86400)

    @router.get(
        "/ephemeral/me",
        summary="Validate an ephemeral token (Bearer ``typ: ephem``)",
    )
    async def oauth_ephemeral_me(request: Request, container: BootstrapContainerDep) -> dict[str, Any]:
        authz = request.headers.get("authorization") or ""
        if not authz.lower().startswith("bearer "):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
        token = authz.split(" ", 1)[1].strip()
        try:
            payload = container.token_service.decode_verified_token(token)
        except (DecodeError, ExpiredSignatureError, InvalidTokenError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
            ) from None
        if payload.get("typ") != "ephem":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Ephemeral token required",
            )
        jti = str(payload.get("jti", "")).strip()
        if not jti:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing jti")
        if await is_ephemeral_jti_revoked(jti):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked")
        return {
            "client_id": str(payload.get("sub", "")),
            "tenant_id": str(payload.get("tid", "")),
            "scope": str(payload.get("scope", "")),
            "jti": jti,
        }

    return router
