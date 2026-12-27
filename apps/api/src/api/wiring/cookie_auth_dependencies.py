"""FastAPI dependencies for legacy cookie + JWT session flows (composition root)."""

from __future__ import annotations

from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request, status
from infrastructure.adapters.auth.jwt_handler import JWTHandler
from infrastructure.adapters.auth.session_manager import SessionManager
from infrastructure.adapters.cache.session_store import SessionData
from infrastructure.database.models import PlatformUser
from sqlalchemy.ext.asyncio import AsyncSession

from api.config.jwt_policy_factory import jwt_handler_from_settings
from api.config.settings import BackendAPISettings, get_settings
from api.database.session import get_session


def get_legacy_jwt_handler(settings: BackendAPISettings = Depends(get_settings)) -> JWTHandler:
    return jwt_handler_from_settings(settings)


async def get_session_manager(
    db: AsyncSession = Depends(get_session),
    jwt_handler: JWTHandler = Depends(get_legacy_jwt_handler),
) -> SessionManager:
    return SessionManager(db, jwt_handler)


async def get_current_session(
    access_token: Annotated[str | None, Cookie()] = None,
    session_manager: SessionManager = Depends(get_session_manager),
) -> SessionData:
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    session_data = await session_manager.validate_session(access_token)

    if not session_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return session_data


async def get_current_platform_user(
    access_token: Annotated[str | None, Cookie()] = None,
    session_manager: SessionManager = Depends(get_session_manager),
) -> PlatformUser:
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    platform_user = await session_manager.get_platform_user_from_token(access_token)

    if not platform_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return platform_user


async def get_optional_platform_user(
    access_token: Annotated[str | None, Cookie()] = None,
    session_manager: SessionManager = Depends(get_session_manager),
) -> PlatformUser | None:
    if not access_token:
        return None

    return await session_manager.get_platform_user_from_token(access_token)


class AuthenticationMiddleware:
    """Attach cookie token presence to ``request.state`` for downstream handlers."""

    def __init__(self, app: object) -> None:
        self.app = app

    async def __call__(self, request: Request, call_next):
        access_token = request.cookies.get("access_token")
        request.state.access_token = access_token
        request.state.authenticated = access_token is not None
        response = await call_next(request)
        return response


CurrentSession = Annotated[SessionData, Depends(get_current_session)]
CurrentPlatformUser = Annotated[PlatformUser, Depends(get_current_platform_user)]
OptionalPlatformUser = Annotated[PlatformUser | None, Depends(get_optional_platform_user)]
