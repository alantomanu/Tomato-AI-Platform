"""API v1 router with RESTful endpoints."""

from fastapi import APIRouter

from api.api.tomato_control import router as tomato_control_router
from api.api.tomato_registry import router as tomato_registry_router
from api.wiring.v1_applications_router import create_applications_router
from api.wiring.v1_oauth_router import create_oauth_router


def build_api_v1_router(prefix: str) -> APIRouter:
    """Build API v1 router (machine JWT + applications)."""
    router = APIRouter(prefix=prefix, tags=["api-v1"])

    @router.get("", summary="API v1 root")
    @router.get("/", include_in_schema=False)
    async def api_v1_root() -> dict[str, str]:
        return {
            "status": "ready",
            "service": "backend-api",
            "version": "v1",
            "docs": "Caller authentication: client_id + client_secret → POST /auth/oauth/token "
            "(grant_type=client_credentials) for machine JWT (typ: app). "
            "Manage applications: Bearer with scope api:applications:register.",
        }

    router.include_router(create_oauth_router())
    router.include_router(create_applications_router())
    router.include_router(tomato_control_router)
    router.include_router(tomato_registry_router)

    return router
