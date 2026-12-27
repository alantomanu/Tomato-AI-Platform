"""Revoke a portal browser session if it belongs to the operator's tenant."""

from __future__ import annotations

from domain.entities.auth import SessionId
from domain.errors.auth_errors import SessionNotFoundError
from domain.repositories.auth_repository import SessionRepository
from domain.repositories.platform_user_repository import PlatformUserRepository
from domain.value_objects.identifiers import PlatformUserId

from application.use_cases.commands.logout import LogoutUseCase


class RevokeTenantOperatorBrowserSessionUseCase:
    """End another sign-in in the same tenant (or the caller's own session)."""

    def __init__(
        self,
        platform_user_repository: PlatformUserRepository,
        session_repository: SessionRepository,
        logout_use_case: LogoutUseCase,
    ) -> None:
        self._platform_user_repository = platform_user_repository
        self._session_repository = session_repository
        self._logout_use_case = logout_use_case

    async def execute(self, operator_user_id: PlatformUserId, target_session_id: str) -> None:
        admin_tenant = await self._platform_user_repository.find_tenant_id_for_member(operator_user_id)
        if admin_tenant is None:
            raise SessionNotFoundError(target_session_id)

        row = await self._session_repository.find_by_id(SessionId(value=target_session_id))
        if row is None:
            raise SessionNotFoundError(target_session_id)

        subject_tenant = await self._platform_user_repository.find_tenant_id_for_member(row.user_id)
        if subject_tenant is None or subject_tenant != admin_tenant:
            raise SessionNotFoundError(target_session_id)

        await self._logout_use_case.execute(target_session_id)
