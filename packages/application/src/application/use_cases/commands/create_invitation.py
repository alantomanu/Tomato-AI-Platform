"""Use case for creating and sending user invitations."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime
from hashlib import sha256

from domain.entities.invitation import Invitation, InvitationId, InviteeRole
from domain.events.invitation import InvitationCreated
from domain.repositories.invitation_repository import InvitationRepository
from domain.rules.invitation_rules import InvitationRules
from domain.value_objects.identifiers import PlatformUserId
from eventing.interfaces import EventPublisher


class CreateInvitationCommand:
    """Command to create a new invitation."""

    def __init__(
        self,
        email: str,
        role: InviteeRole,
        invited_by: PlatformUserId,
        invited_by_role: str,
        tenant_id: uuid.UUID,
        expires_in_days: int = 7,
        metadata: dict[str, str] | None = None,
    ):
        """Initialize command."""
        self.email = email
        self.role = role
        self.invited_by = invited_by
        self.invited_by_role = invited_by_role
        self.tenant_id = tenant_id
        self.expires_in_days = expires_in_days
        self.metadata = metadata or {}


class CreateInvitationResult:
    """Result of invitation creation."""

    def __init__(
        self,
        invitation_id: str,
        email: str,
        token: str,
        expires_at: datetime,
    ):
        """Initialize result."""
        self.invitation_id = invitation_id
        self.email = email
        self.token = token
        self.expires_at = expires_at


class CreateInvitationUseCase:
    """
    Use case for creating user invitations.

    Business rules enforced:
    - Only admins can create invitations
    - Email must not have pending invitation
    - Expiration period must be valid
    - Token must be cryptographically secure
    """

    def __init__(
        self,
        invitation_repository: InvitationRepository,
        event_publisher: EventPublisher,
    ):
        """Initialize use case."""
        self._invitation_repo = invitation_repository
        self._event_publisher = event_publisher

    async def execute(
        self,
        command: CreateInvitationCommand,
        current_time: datetime,
    ) -> CreateInvitationResult:
        """
        Execute invitation creation.

        Args:
            command: Create invitation command
            current_time: Current timestamp

        Returns:
            CreateInvitationResult with invitation details

        Raises:
            ValueError: If validation fails
        """
        # Business rule: Only admins can invite
        if not InvitationRules.can_user_invite(command.invited_by, command.invited_by_role):
            raise ValueError("Only administrators can send invitations")

        # Validate expiration period
        InvitationRules.validate_expiration_period(command.expires_in_days)

        # Business rule: Email must not have pending invitation
        pending_count = await self._invitation_repo.count_pending_by_email(command.email)
        if pending_count > 0:
            raise ValueError(f"Email {command.email} already has a pending invitation")

        # Generate secure token
        raw_token = secrets.token_urlsafe(32)
        token_hash = sha256(raw_token.encode()).hexdigest()

        # Create invitation ID
        invitation_id = InvitationId(f"inv_{secrets.token_urlsafe(16)}")

        # Create invitation entity
        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=command.tenant_id,
            email=command.email,
            role=command.role,
            invited_by=command.invited_by,
            token_hash=token_hash,
            current_time=current_time,
            expires_in_days=command.expires_in_days,
            metadata=command.metadata,
        )

        # Save invitation
        await self._invitation_repo.save(invitation)

        # Publish event
        event = InvitationCreated.create(
            invitation_id=str(invitation.id),
            email=invitation.email,
            role=invitation.role.value,
            invited_by=str(invitation.invited_by),
            expires_at=invitation.expires_at,
            metadata=invitation.metadata,
            timestamp=current_time,
        )
        await self._event_publisher.publish(event)

        return CreateInvitationResult(
            invitation_id=str(invitation.id),
            email=invitation.email,
            token=raw_token,
            expires_at=invitation.expires_at,
        )
