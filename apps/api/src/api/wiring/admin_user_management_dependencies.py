"""Composition root for admin user / invitation routes."""

from __future__ import annotations

from application.ports.admin_user_management_persistence import InvitationAuthProtocol
from application.use_cases.commands.admin_user_management.operations import (
    AdminUserManagementOperationsUseCase,
)
from fastapi import Depends
from infrastructure.adapters.database.sqlalchemy_admin_user_management_persistence import (
    SqlAlchemyAdminUserManagementPersistence,
)
from sqlalchemy.ext.asyncio import AsyncSession

from api.config.settings import BackendAPISettings, get_settings
from api.database.session import get_session


async def get_admin_user_management_persistence(
    db: AsyncSession = Depends(get_session),
    settings: BackendAPISettings = Depends(get_settings),
) -> SqlAlchemyAdminUserManagementPersistence:
    auth: InvitationAuthProtocol = settings.auth
    return SqlAlchemyAdminUserManagementPersistence(db, auth)


async def get_admin_user_management_operations_use_case(
    persistence: SqlAlchemyAdminUserManagementPersistence = Depends(get_admin_user_management_persistence),
) -> AdminUserManagementOperationsUseCase:
    return AdminUserManagementOperationsUseCase(persistence)
