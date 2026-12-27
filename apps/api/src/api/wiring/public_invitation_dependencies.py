"""Composition root for public invitation / registration routes."""

from __future__ import annotations

from application.use_cases.commands.public_registration.accept_invitation import (
    AcceptPublicRegistrationInvitationUseCase,
)
from application.use_cases.commands.public_registration.get_invitation_details import (
    GetPublicInvitationDetailsUseCase,
)
from fastapi import Depends
from infrastructure.adapters.database.sqlalchemy_public_registration_persistence import (
    SqlAlchemyPublicRegistrationPersistence,
)
from sqlalchemy.ext.asyncio import AsyncSession

from api.database.session import get_session


async def get_public_registration_persistence(
    db: AsyncSession = Depends(get_session),
) -> SqlAlchemyPublicRegistrationPersistence:
    return SqlAlchemyPublicRegistrationPersistence(db)


async def get_get_public_invitation_details_use_case(
    persistence: SqlAlchemyPublicRegistrationPersistence = Depends(get_public_registration_persistence),
) -> GetPublicInvitationDetailsUseCase:
    return GetPublicInvitationDetailsUseCase(persistence)


async def get_accept_public_registration_invitation_use_case(
    persistence: SqlAlchemyPublicRegistrationPersistence = Depends(get_public_registration_persistence),
) -> AcceptPublicRegistrationInvitationUseCase:
    return AcceptPublicRegistrationInvitationUseCase(persistence)
