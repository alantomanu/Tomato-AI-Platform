"""Composition helpers for Tomato gateway and control-plane routes."""

from __future__ import annotations

from typing import Annotated, Any

from application.tomato.authenticate import authenticate_bearer_key
from application.tomato.complete_chat import CompleteChat
from application.tomato.dashboard import TomatoDashboard
from application.tomato.eval_hooks import EvalHooks
from application.tomato.mcp_tools import TomatoMcpTools
from application.tomato.ports import ApiKeyRecord
from application.tomato.registry import EvalControl, PromptRegistry
from application.tomato.teams import TeamManagement
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from api.database.session import get_session
from api.tomato.runtime import (
    build_complete_chat,
    build_dashboard,
    build_eval_control,
    build_eval_hooks,
    build_gateway_key_repository,
    build_guardrails,
    build_prompt_registry,
    build_providers,
    build_shadow_report,
    build_team_management,
    tomato_settings,
)
from api.tomato.settings import TomatoRuntimeSettings

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_tomato_settings() -> TomatoRuntimeSettings:
    return tomato_settings()


TomatoSettingsDep = Annotated[TomatoRuntimeSettings, Depends(get_tomato_settings)]


async def get_complete_chat(request: Request) -> CompleteChat:
    settings = request.app.state.bootstrap_container.settings
    return await build_complete_chat(
        redis_url=settings.redis_url,
        event_bus_dsn=settings.messaging.event_bus_dsn,
    )


def get_team_management(session: SessionDep) -> TeamManagement:
    return build_team_management(session)


def get_dashboard(session: SessionDep) -> TomatoDashboard:
    return build_dashboard(session)


def get_mcp_tools(session: SessionDep) -> TomatoMcpTools:
    return TomatoMcpTools(build_dashboard(session))


def get_eval_hooks(session: SessionDep) -> EvalHooks:
    return build_eval_hooks(session)


def get_prompt_registry(session: SessionDep) -> PromptRegistry:
    return build_prompt_registry(session)


async def get_eval_control(request: Request, session: SessionDep) -> EvalControl:
    settings = request.app.state.bootstrap_container.settings
    return await build_eval_control(session, event_bus_dsn=settings.messaging.event_bus_dsn)


def get_guardrails(session: SessionDep):
    return build_guardrails(session)


def get_shadow_report(session: SessionDep):
    return build_shadow_report(session)


async def authenticate_gateway_key(
    settings: TomatoRuntimeSettings,
    authorization: str | None,
) -> ApiKeyRecord:
    return await authenticate_bearer_key(
        authorization,
        build_gateway_key_repository(),
        settings.api_key_pepper,
    )


def provider_map(settings: TomatoRuntimeSettings) -> dict[str, Any]:
    return build_providers(settings)
