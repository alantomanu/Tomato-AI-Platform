"""Dependency wiring for backend-api.

The bootstrap layer composes interfaces and implementations only.
It must not contain business logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from application.runtime.live_auth_wiring import build_live_auth_wiring
from infrastructure.adapters.auth.token_service import JWTTokenService

from api.config.live_auth_transaction_config import live_auth_transaction_config
from api.config.settings import ServiceSettings
from api.database.session import get_session_factory


class OutboxDispatcher(Protocol):
    """Application-facing abstraction for dispatching outbox records."""

    async def dispatch_pending(self) -> int:
        """Dispatch pending outbox records and return number dispatched."""


class NoopOutboxDispatcher:
    """Placeholder outbox dispatcher used until persistence wiring is added."""

    async def dispatch_pending(self) -> int:
        return 0


@dataclass(frozen=True)
class BootstrapContainer:
    """Holds resolved dependency implementations for the running service."""

    settings: ServiceSettings
    outbox_dispatcher: OutboxDispatcher

    token_service: JWTTokenService
    request_magic_link_use_case: object
    verify_magic_link_use_case: object
    refresh_session_use_case: object
    logout_use_case: object
    get_current_session_use_case: object
    list_tenant_operator_browser_sessions_use_case: object
    revoke_tenant_operator_browser_session_use_case: object


def build_container(settings: ServiceSettings) -> BootstrapContainer:
    """Assemble backend-api dependency graph without business logic."""

    (
        token_service,
        request_magic_link_use_case,
        verify_magic_link_use_case,
        refresh_session_use_case,
        logout_use_case,
        get_current_session_use_case,
        list_tenant_operator_browser_sessions_use_case,
        revoke_tenant_operator_browser_session_use_case,
    ) = build_live_auth_wiring(
        get_session_factory(),
        live_auth_transaction_config(settings),
    )

    return BootstrapContainer(
        settings=settings,
        outbox_dispatcher=NoopOutboxDispatcher(),
        token_service=token_service,
        request_magic_link_use_case=request_magic_link_use_case,
        verify_magic_link_use_case=verify_magic_link_use_case,
        refresh_session_use_case=refresh_session_use_case,
        logout_use_case=logout_use_case,
        get_current_session_use_case=get_current_session_use_case,
        list_tenant_operator_browser_sessions_use_case=list_tenant_operator_browser_sessions_use_case,
        revoke_tenant_operator_browser_session_use_case=revoke_tenant_operator_browser_session_use_case,
    )
