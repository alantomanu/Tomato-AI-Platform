"""Use case for revoking invitations."""

from datetime import datetime

from domain.entities.invitation import InvitationId
from domain.events.invitation import InvitationRevoked
from domain.repositories.invitation_repository import InvitationRepository
from domain.rules.invitation_rules import InvitationRules
from domain.value_objects.identifiers import PlatformUserId
from eventing.interfaces import EventPublisher


class RevokeInvitationCommand:
    """Command to revoke an invitation."""

    def __init__(
        self,
        invitation_id: str,
        revoked_by: PlatformUserId,
        revoked_by_role: str,
        reason: str | None = None,
    ):
        """Initialize command."""
        self.invitation_id = invitation_id
        self.revoked_by = revoked_by
        self.revoked_by_role = revoked_by_role
        self.reason = reason


class RevokeInvitationResult:
    """Result of invitation revocation."""

    def __init__(
        self,
        invitation_id: str,
        email: str,
        revoked_at: datetime,
    ):
        """Initialize result."""
        self.invitation_id = invitation_id
        self.email = email
        self.revoked_at = revoked_at


class RevokeInvitationUseCase:
    """
    Use case for revoking invitations.

    Business rules enforced:
    - Only admins can revoke invitations
    - Invitation creator can revoke their own invitations
    - Cannot revoke accepted invitations
    - Cannot revoke already revoked invitations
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
        command: RevokeInvitationCommand,
        current_time: datetime,
    ) -> RevokeInvitationResult:
        """
        Execute invitation revocation.

        Args:
            command: Revoke invitation command
            current_time: Current timestamp

        Returns:
            RevokeInvitationResult with revocation details

        Raises:
            ValueError: If validation fails
        """
        # Find invitation
        invitation_id = InvitationId(command.invitation_id)
        invitation = await self._invitation_repo.find_by_id(invitation_id)
        if not invitation:
            raise ValueError(f"Invitation {command.invitation_id} not found")

        # Business rule: Check if user can revoke
        if not InvitationRules.can_revoke_invitation(
            invitation,
            command.revoked_by,
            command.revoked_by_role,
        ):
            raise ValueError("You do not have permission to revoke this invitation")

        # Revoke invitation
        invitation.revoke(command.revoked_by, current_time, command.reason)

        # Save invitation
        await self._invitation_repo.save(invitation)

        # Publish event
        event = InvitationRevoked.create(
            invitation_id=str(invitation.id),
            email=invitation.email,
            revoked_by=str(command.revoked_by),
            revoked_at=current_time,
            reason=command.reason,
            timestamp=current_time,
        )
        await self._event_publisher.publish(event)

        return RevokeInvitationResult(
            invitation_id=str(invitation.id),
            email=invitation.email,
            revoked_at=current_time,
        )
