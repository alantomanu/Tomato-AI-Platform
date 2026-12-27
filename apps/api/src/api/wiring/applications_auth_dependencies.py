"""Auth for ``/applications``: machine Bearer JWT."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import DecodeError, ExpiredSignatureError, InvalidTokenError

from api.api.errors.codes import ErrorCode
from api.api.errors.messages import get_error_message

SCOPE_API_APPLICATIONS_REGISTER = "api:applications:register"

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class ApplicationsCaller:
    """Resolved tenant for application management."""

    tenant_id: uuid.UUID
    app_client_id: str


def _applications_caller_from_machine_bearer(
    request: Request,
    token: str,
) -> ApplicationsCaller:
    """Resolve caller from a non-empty Bearer token (must be ``typ: app`` with register scope)."""
    container = request.app.state.bootstrap_container
    token_service = container.token_service

    try:
        payload = token_service.decode_verified_token(token)
    except (DecodeError, ExpiredSignatureError, InvalidTokenError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": ErrorCode.UNAUTHORIZED.value,
                "message": get_error_message(ErrorCode.UNAUTHORIZED),
            },
        ) from None

    if payload.get("typ") != "app":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": ErrorCode.UNAUTHORIZED.value,
                "message": get_error_message(ErrorCode.UNAUTHORIZED),
            },
        )

    scope_str = str(payload.get("scope", ""))
    granted = frozenset(s for s in scope_str.split() if s)
    if SCOPE_API_APPLICATIONS_REGISTER not in granted:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error_code": ErrorCode.INSUFFICIENT_PERMISSIONS.value,
                "message": get_error_message(ErrorCode.INSUFFICIENT_PERMISSIONS),
            },
        )

    try:
        tid = uuid.UUID(str(payload.get("tid", "")))
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": ErrorCode.UNAUTHORIZED.value,
                "message": get_error_message(ErrorCode.UNAUTHORIZED),
            },
        ) from None

    app_sub = str(payload.get("sub", "")).strip()
    if not app_sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": ErrorCode.UNAUTHORIZED.value,
                "message": get_error_message(ErrorCode.UNAUTHORIZED),
            },
        )

    return ApplicationsCaller(tenant_id=tid, app_client_id=app_sub)


async def require_applications_caller(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> ApplicationsCaller:
    """Require a valid ``typ: app`` Bearer with ``api:applications:register``."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": ErrorCode.UNAUTHORIZED.value,
                "message": get_error_message(ErrorCode.UNAUTHORIZED),
            },
        )
    token = credentials.credentials.strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": ErrorCode.UNAUTHORIZED.value,
                "message": get_error_message(ErrorCode.UNAUTHORIZED),
            },
        )
    return _applications_caller_from_machine_bearer(request, token)


async def require_applications_caller_or_browser_admin(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> ApplicationsCaller:
    """Require a machine Bearer with ``api:applications:register``."""
    return await require_applications_caller(request, credentials)
