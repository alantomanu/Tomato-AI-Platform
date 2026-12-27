"""Session-cookie auth dependencies (composition root; uses DB for role elevation)."""

from __future__ import annotations

import uuid
from typing import Annotated

from domain.entities.auth import UserRole
from domain.errors.auth_errors import (
    SessionExpiredError,
    SessionNotFoundError,
    SessionRevokedError,
)
from fastapi import Cookie, Depends, HTTPException, Request
from fastapi.security import HTTPBearer
from infrastructure.database.models import PlatformUser
from infrastructure.database.platform_roles import fetch_role_keys_for_user
from sqlalchemy.ext.asyncio import AsyncSession

from api.api.errors.codes import ErrorCode
from api.api.errors.messages import get_error_message
from api.database.session import get_session

security = HTTPBearer(auto_error=False)


async def get_session_id_from_cookie(
    session_id: Annotated[str | None, Cookie(alias="session_id")] = None,
) -> str:
    if not session_id:
        raise HTTPException(
            status_code=401,
            detail={
                "error_code": ErrorCode.UNAUTHORIZED.value,
                "message": get_error_message(ErrorCode.UNAUTHORIZED),
            },
        )
    return session_id


async def get_current_session(
    request: Request,
    session_id: Annotated[str, Depends(get_session_id_from_cookie)],
) -> dict[str, str]:
    container = request.app.state.bootstrap_container

    get_session_use_case = container.get_current_session_use_case

    try:
        session_dto = await get_session_use_case.execute(session_id)

        return {
            "session_id": session_dto.session_id,
            "user_id": session_dto.user_id,
            "email": session_dto.email,
            "role": session_dto.role,
        }
    except (SessionNotFoundError, SessionExpiredError, SessionRevokedError) as e:
        raise HTTPException(
            status_code=401,
            detail={
                "error_code": ErrorCode.UNAUTHORIZED.value,
                "message": get_error_message(ErrorCode.UNAUTHORIZED),
            },
        ) from e


def _platform_user_has_admin_access(assigned: list[str] | None) -> bool:
    if not assigned:
        return False
    s = set(assigned)
    return "admin" in s or "super_admin" in s


async def require_admin(
    session: Annotated[dict[str, str], Depends(get_current_session)],
    db: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    role = session.get("role")
    if role in (UserRole.ADMIN.value, "super_admin"):
        return session

    try:
        uid = uuid.UUID(session["user_id"])
    except (KeyError, ValueError):
        raise HTTPException(
            status_code=403,
            detail={
                "error_code": ErrorCode.INSUFFICIENT_PERMISSIONS.value,
                "message": get_error_message(ErrorCode.INSUFFICIENT_PERMISSIONS),
            },
        ) from None

    platform_user = await db.get(PlatformUser, uid)
    if platform_user is not None:
        keys = await fetch_role_keys_for_user(db, uid)
        if _platform_user_has_admin_access(keys):
            return session

    raise HTTPException(
        status_code=403,
        detail={
            "error_code": ErrorCode.INSUFFICIENT_PERMISSIONS.value,
            "message": get_error_message(ErrorCode.INSUFFICIENT_PERMISSIONS),
        },
    )


async def require_platform_user(
    session: Annotated[dict[str, str], Depends(get_current_session)],
    db: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    role = session.get("role")
    if role in (UserRole.MEMBER.value, UserRole.ADMIN.value, "super_admin"):
        return session

    try:
        uid = uuid.UUID(session["user_id"])
    except (KeyError, ValueError):
        raise HTTPException(
            status_code=403,
            detail={
                "error_code": ErrorCode.INSUFFICIENT_PERMISSIONS.value,
                "message": get_error_message(ErrorCode.INSUFFICIENT_PERMISSIONS),
            },
        ) from None

    platform_user = await db.get(PlatformUser, uid)
    if platform_user is not None:
        keys = await fetch_role_keys_for_user(db, uid)
        if "super_admin" in keys:
            return session

    raise HTTPException(
        status_code=403,
        detail={
            "error_code": ErrorCode.INSUFFICIENT_PERMISSIONS.value,
            "message": get_error_message(ErrorCode.INSUFFICIENT_PERMISSIONS),
        },
    )
