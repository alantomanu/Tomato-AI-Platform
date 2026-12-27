"""Business rules for invitation management."""

from datetime import datetime, timedelta

from domain.entities.invitation import Invitation, InvitationStatus
from domain.value_objects.identifiers import PlatformUserId


class InvitationRules:
    """Business rules for invitation lifecycle and validation."""

    DEFAULT_EXPIRATION_DAYS = 7
    MIN_EXPIRATION_DAYS = 1
    MAX_EXPIRATION_DAYS = 30

    @staticmethod
    def validate_expiration_period(days: int) -> None:
        """
        Validate invitation expiration period.

        Business rule: Invitations must expire between 1 and 30 days.

        Args:
            days: Number of days until expiration

        Raises:
            ValueError: If expiration period is invalid
        """
        if days < InvitationRules.MIN_EXPIRATION_DAYS:
            raise ValueError(f"Invitation must expire in at least {InvitationRules.MIN_EXPIRATION_DAYS} day(s)")
        if days > InvitationRules.MAX_EXPIRATION_DAYS:
            raise ValueError(f"Invitation cannot expire in more than {InvitationRules.MAX_EXPIRATION_DAYS} days")

    @staticmethod
    def can_user_invite(user_id: PlatformUserId, user_role: str) -> bool:
        """
        Check if a user can send invitations.

        Business rule: Only admins can send invitations.

        Args:
            user_id: ID of the user
            user_role: Role of the user

        Returns:
            True if user can send invitations
        """
        return user_role == "admin"

    @staticmethod
    def can_revoke_invitation(invitation: Invitation, revoking_user_id: PlatformUserId, revoking_user_role: str) -> bool:
        """
        Check if a user can revoke an invitation.

        Business rule: Only admins can revoke invitations.
        Additional: User who created the invitation can revoke it.

        Args:
            invitation: Invitation to revoke
            revoking_user_id: ID of the user attempting to revoke
            revoking_user_role: Role of the user

        Returns:
            True if user can revoke the invitation
        """
        if revoking_user_role == "admin":
            return True
        if invitation.invited_by == revoking_user_id:
            return True
        return False

    @staticmethod
    def should_expire_invitation(invitation: Invitation, current_time: datetime) -> bool:
        """
        Check if an invitation should be marked as expired.

        Args:
            invitation: Invitation to check
            current_time: Current time

        Returns:
            True if invitation should be expired
        """
        return (
            invitation.status == InvitationStatus.PENDING
            and current_time >= invitation.expires_at
        )

    @staticmethod
    def validate_email_uniqueness(email: str, existing_emails: list[str]) -> None:
        """
        Validate that an email is not already invited or registered.

        Business rule: One pending invitation per email at a time.

        Args:
            email: Email to validate
            existing_emails: List of emails with pending invitations

        Raises:
            ValueError: If email already has pending invitation
        """
        if email.lower() in [e.lower() for e in existing_emails]:
            raise ValueError(f"Email {email} already has a pending invitation")

    @staticmethod
    def get_expiration_time(current_time: datetime, days: int) -> datetime:
        """
        Calculate expiration time for an invitation.

        Args:
            current_time: Current time
            days: Number of days until expiration

        Returns:
            Expiration datetime
        """
        InvitationRules.validate_expiration_period(days)
        return current_time + timedelta(days=days)
