"""DB-scoped runners for authentication use cases (application + infrastructure composition)."""

from __future__ import annotations

from dataclasses import dataclass

from domain.errors.auth_errors import RefreshTokenInvalidError, SessionNotFoundError
from domain.value_objects.identifiers import PlatformUserId
from infrastructure.adapters.auth.hashing_service import HMACHashingService
from infrastructure.adapters.auth.token_generator import SecureRandomTokenGenerator
from infrastructure.adapters.auth.token_service import JWTTokenService
from infrastructure.adapters.database.auth_clean_repositories import (
    AuthMagicLinkSqlRepository,
    AuthOutboxSqlRepository,
    AuthSessionSqlRepository,
)
from infrastructure.adapters.database.domain_platform_user_repository import (
    SqlDomainPlatformUserRepository,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from application.dto.auth_dto import (
    DeviceContextDTO,
    MagicLinkRequestDTO,
    MagicLinkVerifyDTO,
    RefreshTokenRequestDTO,
)
from application.dto.live_auth_transaction_config import LiveAuthTransactionConfig
from application.services.device_context_service import DeviceContextService
from application.services.token_service import TokenService
from application.use_cases.commands.logout import LogoutUseCase
from application.use_cases.commands.request_magic_link import RequestMagicLinkUseCase
from application.use_cases.commands.revoke_tenant_operator_browser_session import (
    RevokeTenantOperatorBrowserSessionUseCase,
)
from application.use_cases.commands.verify_magic_link import VerifyMagicLinkUseCase
from application.use_cases.queries.list_tenant_operator_browser_sessions import (
    ListTenantOperatorBrowserSessionsUseCase,
)


@dataclass(frozen=True)
class _DisabledRefreshSessionUseCase:
    async def execute(self, _request: RefreshTokenRequestDTO):
        raise RefreshTokenInvalidError("Refresh token flow is not enabled for this deployment.")


class TransactionScopedRequestMagicLink:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        config: LiveAuthTransactionConfig,
    ) -> None:
        self._session_factory = session_factory
        self._config = config

    async def execute(self, request: MagicLinkRequestDTO):
        hashing = HMACHashingService(secret_key=self._config.jwt_secret_key)
        token_generator = SecureRandomTokenGenerator()
        async with self._session_factory() as session:
            try:
                magic_repo = AuthMagicLinkSqlRepository(session)
                platform_user_repo = SqlDomainPlatformUserRepository(session)
                outbox_repo = AuthOutboxSqlRepository(session)
                device_context_service = DeviceContextService()
                use_case = RequestMagicLinkUseCase(
                    magic_link_repository=magic_repo,
                    platform_user_repository=platform_user_repo,
                    outbox_repository=outbox_repo,
                    token_generator=token_generator,
                    hashing_service=hashing,
                    device_context_service=device_context_service,
                    magic_link_base_url=self._config.magic_link_base_url,
                    token_expiry_minutes=self._config.magic_link_expiry_minutes,
                )
                result = await use_case.execute(request)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise


class TransactionScopedVerifyMagicLink:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        config: LiveAuthTransactionConfig,
    ) -> None:
        self._session_factory = session_factory
        self._config = config

    async def execute(
        self,
        request: MagicLinkVerifyDTO,
        device_context: DeviceContextDTO | None = None,
    ):
        hashing = HMACHashingService(secret_key=self._config.jwt_secret_key)
        app_token_service = TokenService(hashing_service=hashing)
        device_context_service = DeviceContextService()
        async with self._session_factory() as session:
            try:
                magic_repo = AuthMagicLinkSqlRepository(session)
                session_repo = AuthSessionSqlRepository(session)
                platform_user_repo = SqlDomainPlatformUserRepository(session)
                outbox_repo = AuthOutboxSqlRepository(session)
                jwt_service = JWTTokenService(
                    secret_key=self._config.jwt_secret_key,
                    algorithm=self._config.jwt_algorithm,
                )
                use_case = VerifyMagicLinkUseCase(
                    magic_link_repository=magic_repo,
                    session_repository=session_repo,
                    platform_user_repository=platform_user_repo,
                    hashing_service=hashing,
                    token_service=app_token_service,
                    jwt_access_token_issuer=jwt_service,
                    device_context_service=device_context_service,
                    outbox_repository=outbox_repo,
                    session_expiry_hours=self._config.session_expiry_hours,
                    super_admin_public_name=self._config.super_admin_public_name,
                    magic_link_base_url=self._config.magic_link_base_url,
                )
                result = await use_case.execute(request, device_context=device_context)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise


class TransactionScopedLogout:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def execute(self, session_id: str) -> None:
        async with self._session_factory() as session:
            try:
                session_repo = AuthSessionSqlRepository(session)
                use_case = LogoutUseCase(session_repository=session_repo, outbox_repository=None)
                await use_case.execute(session_id)
                await session.commit()
            except Exception:
                await session.rollback()
                raise


class TransactionScopedListTenantOperatorBrowserSessions:
    """List active portal sessions for the signed-in operator's tenant."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def execute(self, operator_user_id: str):
        async with self._session_factory() as session:
            try:
                session_repo = AuthSessionSqlRepository(session)
                platform_user_repo = SqlDomainPlatformUserRepository(session)
                use_case = ListTenantOperatorBrowserSessionsUseCase(platform_user_repo, session_repo)
                rows = await use_case.execute(PlatformUserId(value=operator_user_id))
                await session.commit()
                return rows
            except Exception:
                await session.rollback()
                raise


class TransactionScopedRevokeTenantOperatorBrowserSession:
    """Revoke a portal session row when it belongs to the operator's tenant."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def execute(self, operator_user_id: str, target_session_id: str) -> None:
        async with self._session_factory() as session:
            try:
                session_repo = AuthSessionSqlRepository(session)
                platform_user_repo = SqlDomainPlatformUserRepository(session)
                logout = LogoutUseCase(session_repository=session_repo, outbox_repository=None)
                use_case = RevokeTenantOperatorBrowserSessionUseCase(
                    platform_user_repository=platform_user_repo,
                    session_repository=session_repo,
                    logout_use_case=logout,
                )
                await use_case.execute(PlatformUserId(value=operator_user_id), target_session_id)
                await session.commit()
            except SessionNotFoundError:
                await session.rollback()
                raise
            except Exception:
                await session.rollback()
                raise


class TransactionScopedGetCurrentSession:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        config: LiveAuthTransactionConfig,
    ) -> None:
        self._session_factory = session_factory
        self._config = config

    async def execute(self, session_id: str):
        from application.use_cases.queries.get_current_session import GetCurrentSessionUseCase

        async with self._session_factory() as session:
            try:
                session_repo = AuthSessionSqlRepository(session)
                platform_user_repo = SqlDomainPlatformUserRepository(session)
                use_case = GetCurrentSessionUseCase(
                    session_repository=session_repo,
                    platform_user_repository=platform_user_repo,
                    auth_super_admin_public_name=self._config.super_admin_public_name,
                )
                result = await use_case.execute(session_id)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise


def build_live_auth_wiring(
    session_factory: async_sessionmaker[AsyncSession],
    config: LiveAuthTransactionConfig,
):
    """Construct auth collaborators expected by the v1 auth HTTP router."""
    jwt_service = JWTTokenService(
        secret_key=config.jwt_secret_key,
        algorithm=config.jwt_algorithm,
    )
    return (
        jwt_service,
        TransactionScopedRequestMagicLink(session_factory, config),
        TransactionScopedVerifyMagicLink(session_factory, config),
        _DisabledRefreshSessionUseCase(),
        TransactionScopedLogout(session_factory),
        TransactionScopedGetCurrentSession(session_factory, config),
        TransactionScopedListTenantOperatorBrowserSessions(session_factory),
        TransactionScopedRevokeTenantOperatorBrowserSession(session_factory),
    )
