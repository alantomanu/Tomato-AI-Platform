"""Composition root for legacy invitation HTTP routes (create/revoke/accept)."""

from __future__ import annotations

from application.use_cases.commands.create_invitation import CreateInvitationUseCase
from application.use_cases.commands.revoke_invitation import RevokeInvitationUseCase
from domain.repositories.invitation_repository import InvitationRepository
from eventing.interfaces import EventPublisher
from fastapi import Depends
from infrastructure.adapters.database.invitation_repositories import SQLAlchemyInvitationRepository
from sqlalchemy.ext.asyncio import AsyncSession

from api.config.settings import BackendAPISettings, get_settings
from api.database.session import get_session
from api.wiring.mock_event_publisher import get_noop_event_publisher


async def get_invitation_repository(
    db: AsyncSession = Depends(get_session),
) -> InvitationRepository:
    return SQLAlchemyInvitationRepository(db)


async def get_create_invitation_use_case(
    db: AsyncSession = Depends(get_session),
    event_publisher: EventPublisher = Depends(get_noop_event_publisher),
) -> CreateInvitationUseCase:
    return CreateInvitationUseCase(
        invitation_repository=SQLAlchemyInvitationRepository(db),
        event_publisher=event_publisher,
    )


async def get_revoke_invitation_use_case(
    db: AsyncSession = Depends(get_session),
    event_publisher: EventPublisher = Depends(get_noop_event_publisher),
) -> RevokeInvitationUseCase:
    return RevokeInvitationUseCase(
        invitation_repository=SQLAlchemyInvitationRepository(db),
        event_publisher=event_publisher,
    )


def get_api_settings() -> BackendAPISettings:
    """Settings for invitation URL composition (admin vs client-web accept links)."""
    return get_settings()
