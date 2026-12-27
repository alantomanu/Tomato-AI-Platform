"""Repository interfaces for facial identity entities."""

from abc import abstractmethod
from datetime import datetime
from typing import Protocol

from domain.entities.facial_identity import (
    FacialIdentityId,
    FacialIdentityProfile,
    IdentityVerificationAttempt,
    VerificationAttemptId,
    VerificationStatus,
)
from domain.value_objects.identifiers import PlatformUserId


class FacialIdentityRepository(Protocol):
    """
    Repository interface for facial identity profile persistence.

    Following Clean Architecture, the domain layer defines the interface,
    and the infrastructure layer provides the implementation.
    """

    @abstractmethod
    async def save(self, profile: FacialIdentityProfile) -> None:
        """
        Save or update a facial identity profile.

        Args:
            profile: Facial identity profile to save
        """
        ...

    @abstractmethod
    async def find_by_id(self, profile_id: FacialIdentityId) -> FacialIdentityProfile | None:
        """
        Find a facial identity profile by its ID.

        Args:
            profile_id: Profile identifier

        Returns:
            Profile if found, None otherwise
        """
        ...

    @abstractmethod
    async def find_by_user_id(self, user_id: PlatformUserId) -> FacialIdentityProfile | None:
        """
        Find a facial identity profile by user ID.

        Business rule: Each user has at most one facial identity profile.

        Args:
            user_id: User identifier

        Returns:
            Profile if found, None otherwise
        """
        ...

    @abstractmethod
    async def exists_for_user(self, user_id: PlatformUserId) -> bool:
        """
        Check if a facial identity profile exists for a user.

        Args:
            user_id: User identifier

        Returns:
            True if profile exists
        """
        ...

    @abstractmethod
    async def delete_by_id(self, profile_id: FacialIdentityId) -> bool:
        """
        Delete a facial identity profile by its ID.

        Args:
            profile_id: Profile identifier

        Returns:
            True if profile was deleted, False if not found
        """
        ...

    @abstractmethod
    async def list_active_face_templates_for_identification(
        self,
    ) -> list[tuple[PlatformUserId, str]]:
        """
        Active profiles that carry a local face template (base64), for 1:N login.

        Returns:
            (user_id, face_embedding_b64) pairs; empty strings skipped.
        """
        ...


class IdentityVerificationRepository(Protocol):
    """
    Repository interface for identity verification attempt persistence.

    Following Clean Architecture, the domain layer defines the interface,
    and the infrastructure layer provides the implementation.
    """

    @abstractmethod
    async def save(self, attempt: IdentityVerificationAttempt) -> None:
        """
        Save an identity verification attempt.

        Args:
            attempt: Verification attempt to save
        """
        ...

    @abstractmethod
    async def find_by_id(self, attempt_id: VerificationAttemptId) -> IdentityVerificationAttempt | None:
        """
        Find a verification attempt by its ID.

        Args:
            attempt_id: Attempt identifier

        Returns:
            Attempt if found, None otherwise
        """
        ...

    @abstractmethod
    async def find_by_user_id(
        self,
        user_id: PlatformUserId,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[IdentityVerificationAttempt]:
        """
        Find verification attempts by user ID.

        Args:
            user_id: User identifier
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of verification attempts
        """
        ...

    @abstractmethod
    async def find_recent_by_user_id(
        self,
        user_id: PlatformUserId,
        since: datetime,
    ) -> list[IdentityVerificationAttempt]:
        """
        Find recent verification attempts by user ID.

        Args:
            user_id: User identifier
            since: Find attempts after this time

        Returns:
            List of recent verification attempts
        """
        ...

    @abstractmethod
    async def count_recent_failures_by_user_id(
        self,
        user_id: PlatformUserId,
        since: datetime,
    ) -> int:
        """
        Count recent failed verification attempts by user ID.

        Args:
            user_id: User identifier
            since: Count failures after this time

        Returns:
            Number of failed attempts
        """
        ...

    @abstractmethod
    async def find_by_assessment_session(
        self,
        assessment_session_id: str,
    ) -> IdentityVerificationAttempt | None:
        """
        Find verification attempt by assessment session ID.

        Args:
            assessment_session_id: Assessment session identifier

        Returns:
            Verification attempt if found, None otherwise
        """
        ...

    @abstractmethod
    async def count_for_assessment_session_since(
        self,
        assessment_session_id: str,
        since: datetime,
    ) -> int:
        """
        Count verification attempts tied to an assessment session since ``since``.

        Used to cap abuse on unit-assessment identity checks.
        """
        ...

    @abstractmethod
    async def find_by_status(
        self,
        status: VerificationStatus,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[IdentityVerificationAttempt]:
        """
        Find verification attempts by status.

        Args:
            status: Verification status
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of verification attempts
        """
        ...
