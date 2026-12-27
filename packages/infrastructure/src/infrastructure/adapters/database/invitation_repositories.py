"""SQLAlchemy repository implementations for invitation entities."""

from __future__ import annotations

from datetime import datetime

from domain.entities.invitation import Invitation, InvitationId, InvitationStatus, InviteeRole
from domain.value_objects.identifiers import PlatformUserId
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.adapters.database.invitation_models import InvitationModel


class SQLAlchemyInvitationRepository:
    """SQLAlchemy implementation of InvitationRepository."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize repository with database session."""
        self._session = session

    async def save(self, invitation: Invitation) -> None:
        """Save or update an invitation."""
        model = InvitationModel(
            id=str(invitation.id),
            tenant_id=invitation.tenant_id,
            email=invitation.email,
            role=invitation.role.value,
            invitee_name=None,
            roles=[invitation.role.value],
            invited_by=str(invitation.invited_by),
            token_hash=invitation.token_hash or "",
            status=invitation.status.value,
            created_at=invitation.created_at,
            expires_at=invitation.expires_at,
            accepted_at=invitation.accepted_at,
            accepted_by_user_id=str(invitation.accepted_by_user_id)
            if invitation.accepted_by_user_id
            else None,
            revoked_at=invitation.revoked_at,
            revoked_by=str(invitation.revoked_by) if invitation.revoked_by else None,
            revocation_reason=invitation.revocation_reason,
            extra_metadata=invitation.metadata,
        )

        await self._session.merge(model)
        await self._session.commit()

    async def find_by_id(self, invitation_id: InvitationId) -> Invitation | None:
        """Find an invitation by its ID."""
        stmt = select(InvitationModel).where(InvitationModel.id == str(invitation_id))
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()

        if not model:
            return None

        return self._to_entity(model)

    async def find_by_token_hash(self, token_hash: str) -> Invitation | None:
        """Find an invitation by its token hash."""
        stmt = select(InvitationModel).where(InvitationModel.token_hash == token_hash)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()

        if not model:
            return None

        return self._to_entity(model)

    async def find_by_email(self, email: str) -> list[Invitation]:
        """Find all invitations for an email address."""
        stmt = select(InvitationModel).where(InvitationModel.email == email)
        result = await self._session.execute(stmt)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def find_pending_by_email(self, email: str) -> Invitation | None:
        """Find a pending invitation for an email address."""
        stmt = (
            select(InvitationModel)
            .where(InvitationModel.email == email)
            .where(InvitationModel.status == InvitationStatus.PENDING.value)
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()

        if not model:
            return None

        return self._to_entity(model)

    async def find_by_status(
        self,
        status: InvitationStatus,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[Invitation]:
        """Find invitations by status."""
        stmt = select(InvitationModel).where(InvitationModel.status == status.value)

        if offset:
            stmt = stmt.offset(offset)
        if limit:
            stmt = stmt.limit(limit)

        result = await self._session.execute(stmt)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def find_expired(self, current_time: datetime) -> list[Invitation]:
        """Find expired pending invitations."""
        stmt = (
            select(InvitationModel)
            .where(InvitationModel.status == InvitationStatus.PENDING.value)
            .where(InvitationModel.expires_at < current_time)
        )
        result = await self._session.execute(stmt)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def count_pending_by_email(self, email: str) -> int:
        """Count pending invitations for an email."""
        stmt = (
            select(func.count())
            .select_from(InvitationModel)
            .where(InvitationModel.email == email)
            .where(InvitationModel.status == InvitationStatus.PENDING.value)
        )
        result = await self._session.execute(stmt)
        return result.scalar() or 0

    async def delete_by_id(self, invitation_id: InvitationId) -> bool:
        """Delete an invitation by its ID."""
        stmt = delete(InvitationModel).where(InvitationModel.id == str(invitation_id))
        result = await self._session.execute(stmt)
        await self._session.commit()
        return (result.rowcount or 0) > 0

    def _to_entity(self, model: InvitationModel) -> Invitation:
        """Convert model to entity."""
        return Invitation(
            id=InvitationId(model.id),
            tenant_id=model.tenant_id,
            email=model.email,
            role=InviteeRole(model.role),
            invited_by=PlatformUserId(model.invited_by),
            created_at=model.created_at,
            expires_at=model.expires_at,
            status=InvitationStatus(model.status),
            token_hash=model.token_hash,
            accepted_at=model.accepted_at,
            accepted_by_user_id=PlatformUserId(model.accepted_by_user_id) if model.accepted_by_user_id else None,
            revoked_at=model.revoked_at,
            revoked_by=PlatformUserId(model.revoked_by) if model.revoked_by else None,
            revocation_reason=model.revocation_reason,
            metadata=model.extra_metadata or {},
        )
