"""List active portal browser sessions for the operator's tenant."""

from __future__ import annotations

from domain.entities.auth import TenantOperatorBrowserSession
from domain.repositories.auth_repository import SessionRepository
from domain.repositories.platform_user_repository import PlatformUserRepository
from domain.value_objects.identifiers import PlatformUserId


class ListTenantOperatorBrowserSessionsUseCase:
    """Return active sign-in sessions for all members in the caller's tenant."""

    def __init__(
        self,
        platform_user_repository: PlatformUserRepository,
        session_repository: SessionRepository,
    ) -> None:
        self._platform_user_repository = platform_user_repository
        self._session_repository = session_repository

    async def execute(self, operator_user_id: PlatformUserId) -> list[TenantOperatorBrowserSession]:
        tenant_id = await self._platform_user_repository.find_tenant_id_for_member(operator_user_id)
        if tenant_id is None:
            return []
        return await self._session_repository.list_active_operator_sessions_for_tenant(tenant_id)
