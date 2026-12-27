"""Repository interfaces for invitation entities."""

from abc import abstractmethod
from datetime import datetime
from typing import Protocol

from domain.entities.invitation import Invitation, InvitationId, InvitationStatus


class InvitationRepository(Protocol):
    """
    Repository interface for invitation persistence.

    Following Clean Architecture, the domain layer defines the interface,
    and the infrastructure layer provides the implementation.
    """

    @abstractmethod
    async def save(self, invitation: Invitation) -> None:
        """
        Save or update an invitation.

        Args:
            invitation: Invitation entity to save
        """
        ...

    @abstractmethod
    async def find_by_id(self, invitation_id: InvitationId) -> Invitation | None:
        """
        Find an invitation by its ID.

        Args:
            invitation_id: Invitation identifier

        Returns:
            Invitation if found, None otherwise
        """
        ...

    @abstractmethod
    async def find_by_token_hash(self, token_hash: str) -> Invitation | None:
        """
        Find an invitation by its token hash.

        Args:
            token_hash: Hashed invitation token

        Returns:
            Invitation if found, None otherwise
        """
        ...

    @abstractmethod
    async def find_by_email(self, email: str) -> list[Invitation]:
        """
        Find all invitations for an email address.

        Args:
            email: Email address

        Returns:
            List of invitations
        """
        ...

    @abstractmethod
    async def find_pending_by_email(self, email: str) -> Invitation | None:
        """
        Find a pending invitation for an email address.

        Args:
            email: Email address

        Returns:
            Pending invitation if found, None otherwise
        """
        ...

    @abstractmethod
    async def find_by_status(
        self,
        status: InvitationStatus,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[Invitation]:
        """
        Find invitations by status.

        Args:
            status: Invitation status
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of invitations
        """
        ...

    @abstractmethod
    async def find_expired(self, current_time: datetime) -> list[Invitation]:
        """
        Find expired pending invitations.

        Args:
            current_time: Current time to check against

        Returns:
            List of expired invitations
        """
        ...

    @abstractmethod
    async def count_pending_by_email(self, email: str) -> int:
        """
        Count pending invitations for an email.

        Args:
            email: Email address

        Returns:
            Number of pending invitations
        """
        ...

    @abstractmethod
    async def delete_by_id(self, invitation_id: InvitationId) -> bool:
        """
        Delete an invitation by its ID.

        Args:
            invitation_id: Invitation identifier

        Returns:
            True if invitation was deleted, False if not found
        """
        ...
