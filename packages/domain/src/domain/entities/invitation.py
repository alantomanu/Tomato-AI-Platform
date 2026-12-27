"""Invitation entities for invite-only onboarding."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum

from domain.value_objects.identifiers import PlatformUserId


class InvitationStatus(StrEnum):
    """Status of an invitation."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    EXPIRED = "expired"
    REVOKED = "revoked"


class InviteeRole(StrEnum):
    """Role of the invited user."""

    ADMIN = "admin"
    MEMBER = "member"


@dataclass(frozen=True)
class InvitationId:
    """Value object for invitation identifiers."""

    value: str

    def __post_init__(self) -> None:
        """Validate invitation ID."""
        if not self.value or not self.value.strip():
            raise ValueError("Invitation ID cannot be empty")

    def __str__(self) -> str:
        """String representation of invitation ID."""
        return self.value


@dataclass(frozen=True)
class InvitationToken:
    """Value object for invitation tokens."""

    value: str

    def __post_init__(self) -> None:
        """Validate invitation token."""
        if not self.value or not self.value.strip():
            raise ValueError("Invitation token cannot be empty")
        if len(self.value) < 32:
            raise ValueError("Invitation token must be at least 32 characters")


@dataclass
class Invitation:
    """
    Invitation entity for invite-only onboarding.

    Business rules:
    - Only invited users can register
    - Invitations have expiration time (default 7 days)
    - Invitations are single-use
    - Invitations can be revoked before acceptance
    """

    id: InvitationId
    tenant_id: uuid.UUID
    email: str
    role: InviteeRole
    invited_by: PlatformUserId
    created_at: datetime
    expires_at: datetime
    status: InvitationStatus = InvitationStatus.PENDING
    token_hash: str | None = None
    accepted_at: datetime | None = None
    accepted_by_user_id: PlatformUserId | None = None
    revoked_at: datetime | None = None
    revoked_by: PlatformUserId | None = None
    revocation_reason: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate invitation invariants."""
        if not self.email or "@" not in self.email:
            raise ValueError("Invitation must have a valid email")
        if self.expires_at <= self.created_at:
            raise ValueError("Expiration must be after creation time")
        if self.status == InvitationStatus.ACCEPTED and self.accepted_at is None:
            raise ValueError("Accepted invitation must have acceptance time")
        if self.status == InvitationStatus.REVOKED and self.revoked_at is None:
            raise ValueError("Revoked invitation must have revocation time")

    def is_valid(self, current_time: datetime) -> bool:
        """
        Check if the invitation is valid for acceptance.

        Business rules:
        - Must be in pending status
        - Must not be expired
        - Current time must be before expiration

        Args:
            current_time: Current time to check against

        Returns:
            True if the invitation is still valid
        """
        if self.status != InvitationStatus.PENDING:
            return False
        if current_time >= self.expires_at:
            return False
        return True

    def is_expired(self, current_time: datetime) -> bool:
        """Check if the invitation has expired."""
        return current_time >= self.expires_at

    def accept(self, user_id: PlatformUserId, current_time: datetime) -> None:
        """
        Accept the invitation.

        Business rule: Can only accept pending and non-expired invitations.

        Args:
            user_id: ID of the user accepting the invitation
            current_time: Time when the invitation was accepted

        Raises:
            ValueError: If invitation is not valid for acceptance
        """
        if not self.is_valid(current_time):
            raise ValueError("Cannot accept invalid or expired invitation")

        self.status = InvitationStatus.ACCEPTED
        self.accepted_at = current_time
        self.accepted_by_user_id = user_id

    def revoke(self, revoked_by: PlatformUserId, current_time: datetime, reason: str | None = None) -> None:
        """
        Revoke the invitation.

        Business rule: Can only revoke pending invitations.

        Args:
            revoked_by: ID of the admin revoking the invitation
            current_time: Time when the invitation was revoked
            reason: Optional reason for revocation

        Raises:
            ValueError: If invitation is already accepted or revoked
        """
        if self.status == InvitationStatus.ACCEPTED:
            raise ValueError("Cannot revoke an accepted invitation")
        if self.status == InvitationStatus.REVOKED:
            raise ValueError("Invitation is already revoked")

        self.status = InvitationStatus.REVOKED
        self.revoked_at = current_time
        self.revoked_by = revoked_by
        self.revocation_reason = reason

    def mark_as_expired(self, current_time: datetime) -> None:
        """
        Mark the invitation as expired.

        Business rule: Only mark as expired if time has passed.

        Args:
            current_time: Current time to check against
        """
        if not self.is_expired(current_time):
            raise ValueError("Cannot mark as expired before expiration time")
        if self.status == InvitationStatus.PENDING:
            self.status = InvitationStatus.EXPIRED

    @staticmethod
    def create(
        invitation_id: InvitationId,
        tenant_id: uuid.UUID,
        email: str,
        role: InviteeRole,
        invited_by: PlatformUserId,
        token_hash: str,
        current_time: datetime,
        expires_in_days: int = 7,
        metadata: dict[str, str] | None = None,
    ) -> "Invitation":
        """
        Factory method to create a new invitation.

        Args:
            invitation_id: Unique invitation ID
            email: Email address of the invitee
            role: Role to assign to the invitee
            invited_by: ID of the admin creating the invitation
            token_hash: Hashed invitation token
            current_time: Current time
            expires_in_days: Number of days until expiration
            metadata: Optional metadata

        Returns:
            New invitation instance
        """
        expires_at = current_time + timedelta(days=expires_in_days)
        return Invitation(
            id=invitation_id,
            tenant_id=tenant_id,
            email=email,
            role=role,
            invited_by=invited_by,
            created_at=current_time,
            expires_at=expires_at,
            status=InvitationStatus.PENDING,
            token_hash=token_hash,
            metadata=metadata or {},
        )
