"""Facial identity entities for biometric authentication."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from domain.value_objects.identifiers import PlatformUserId


class FacialIdentityStatus(StrEnum):
    """Status of a facial identity profile."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"


class VerificationStatus(StrEnum):
    """Status of an identity verification attempt."""

    SUCCESS = "success"
    FAILED = "failed"
    LIVENESS_FAILED = "liveness_failed"
    QUALITY_FAILED = "quality_failed"
    MISMATCH = "mismatch"


@dataclass(frozen=True)
class FacialIdentityId:
    """Value object for facial identity identifiers."""

    value: str

    def __post_init__(self) -> None:
        """Validate facial identity ID."""
        if not self.value or not self.value.strip():
            raise ValueError("Facial identity ID cannot be empty")

    def __str__(self) -> str:
        """String representation of facial identity ID."""
        return self.value


@dataclass(frozen=True)
class VerificationAttemptId:
    """Value object for verification attempt identifiers."""

    value: str

    def __post_init__(self) -> None:
        """Validate verification attempt ID."""
        if not self.value or not self.value.strip():
            raise ValueError("Verification attempt ID cannot be empty")

    def __str__(self) -> str:
        """String representation of verification attempt ID."""
        return self.value


@dataclass
class FacialIdentityProfile:
    """
    Facial identity profile for biometric authentication.

    Business rules:
    - Each user has exactly one facial identity profile
    - Profile is enrolled during registration
    - Raw biometric data must be encrypted at rest
    - Profile can be suspended or revoked
    - Profile includes metadata about enrollment quality
    """

    id: FacialIdentityId
    user_id: PlatformUserId
    enrolled_at: datetime
    status: FacialIdentityStatus = FacialIdentityStatus.ACTIVE
    encrypted_biometric_reference: str | None = None
    biometric_storage_key: str | None = None
    enrollment_quality_score: float = 0.0
    last_verified_at: datetime | None = None
    verification_count: int = 0
    failed_verification_count: int = 0
    suspended_at: datetime | None = None
    revoked_at: datetime | None = None
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate facial identity profile invariants."""
        if self.enrollment_quality_score < 0.0 or self.enrollment_quality_score > 1.0:
            raise ValueError("Enrollment quality score must be between 0.0 and 1.0")
        if self.status == FacialIdentityStatus.SUSPENDED and self.suspended_at is None:
            raise ValueError("Suspended profile must have suspension time")
        if self.status == FacialIdentityStatus.REVOKED and self.revoked_at is None:
            raise ValueError("Revoked profile must have revocation time")
        if self.verification_count < 0:
            raise ValueError("Verification count cannot be negative")
        if self.failed_verification_count < 0:
            raise ValueError("Failed verification count cannot be negative")

    def is_active(self) -> bool:
        """Check if the profile is active and can be used for verification."""
        return self.status == FacialIdentityStatus.ACTIVE

    def suspend(self, current_time: datetime) -> None:
        """
        Suspend the facial identity profile.

        Business rule: Can only suspend active profiles.

        Args:
            current_time: Time when the profile was suspended

        Raises:
            ValueError: If profile is already suspended or revoked
        """
        if self.status == FacialIdentityStatus.SUSPENDED:
            raise ValueError("Profile is already suspended")
        if self.status == FacialIdentityStatus.REVOKED:
            raise ValueError("Cannot suspend a revoked profile")

        self.status = FacialIdentityStatus.SUSPENDED
        self.suspended_at = current_time

    def reactivate(self) -> None:
        """
        Reactivate a suspended facial identity profile.

        Business rule: Can only reactivate suspended profiles.

        Raises:
            ValueError: If profile is not suspended
        """
        if self.status != FacialIdentityStatus.SUSPENDED:
            raise ValueError("Can only reactivate suspended profiles")

        self.status = FacialIdentityStatus.ACTIVE
        self.suspended_at = None

    def revoke(self, current_time: datetime) -> None:
        """
        Revoke the facial identity profile.

        Business rule: Revocation is permanent and cannot be undone.

        Args:
            current_time: Time when the profile was revoked
        """
        if self.status == FacialIdentityStatus.REVOKED:
            raise ValueError("Profile is already revoked")

        self.status = FacialIdentityStatus.REVOKED
        self.revoked_at = current_time

    def record_successful_verification(self, current_time: datetime) -> None:
        """
        Record a successful verification attempt.

        Args:
            current_time: Time of verification
        """
        if not self.is_active():
            raise ValueError("Cannot record verification on inactive profile")

        self.verification_count += 1
        self.last_verified_at = current_time

    def record_failed_verification(self) -> None:
        """
        Record a failed verification attempt.

        Business rule: Multiple failed attempts may trigger suspension.
        """
        if not self.is_active():
            raise ValueError("Cannot record verification on inactive profile")

        self.failed_verification_count += 1

    def should_suspend_due_to_failures(self, threshold: int = 5) -> bool:
        """
        Check if the profile should be suspended due to too many failed verifications.

        Args:
            threshold: Maximum allowed consecutive failures

        Returns:
            True if failures exceed threshold
        """
        return self.failed_verification_count >= threshold

    @staticmethod
    def create(
        profile_id: FacialIdentityId,
        user_id: PlatformUserId,
        biometric_storage_key: str,
        enrollment_quality_score: float,
        current_time: datetime,
        metadata: dict[str, str] | None = None,
    ) -> "FacialIdentityProfile":
        """
        Factory method to create a new facial identity profile.

        Args:
            profile_id: Unique profile ID
            user_id: ID of the user
            biometric_storage_key: Key to retrieve encrypted biometric data
            enrollment_quality_score: Quality score from enrollment
            current_time: Current time
            metadata: Optional metadata

        Returns:
            New facial identity profile instance
        """
        return FacialIdentityProfile(
            id=profile_id,
            user_id=user_id,
            enrolled_at=current_time,
            status=FacialIdentityStatus.ACTIVE,
            biometric_storage_key=biometric_storage_key,
            enrollment_quality_score=enrollment_quality_score,
            verification_count=0,
            failed_verification_count=0,
            metadata=metadata or {},
        )


@dataclass
class IdentityVerificationAttempt:
    """
    Identity verification attempt for assessment entry.

    Business rules:
    - Required before assessment access
    - Includes liveness detection
    - Includes anti-spoofing checks
    - Records detailed verification metadata
    - Failed attempts are audited
    """

    id: VerificationAttemptId
    user_id: PlatformUserId
    facial_identity_id: FacialIdentityId
    attempted_at: datetime
    status: VerificationStatus
    confidence_score: float = 0.0
    liveness_passed: bool = False
    liveness_score: float = 0.0
    quality_score: float = 0.0
    anti_spoof_passed: bool = False
    assessment_session_id: str | None = None
    failure_reason: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate verification attempt invariants."""
        if self.confidence_score < 0.0 or self.confidence_score > 1.0:
            raise ValueError("Confidence score must be between 0.0 and 1.0")
        if self.liveness_score < 0.0 or self.liveness_score > 1.0:
            raise ValueError("Liveness score must be between 0.0 and 1.0")
        if self.quality_score < 0.0 or self.quality_score > 1.0:
            raise ValueError("Quality score must be between 0.0 and 1.0")
        if self.status == VerificationStatus.SUCCESS and not self.liveness_passed:
            raise ValueError("Successful verification must have passed liveness check")
        if self.status == VerificationStatus.SUCCESS and not self.anti_spoof_passed:
            raise ValueError("Successful verification must have passed anti-spoof check")

    def is_successful(self) -> bool:
        """Check if the verification was successful."""
        return self.status == VerificationStatus.SUCCESS

    def is_liveness_failure(self) -> bool:
        """Check if the verification failed due to liveness detection."""
        return self.status == VerificationStatus.LIVENESS_FAILED

    def is_quality_failure(self) -> bool:
        """Check if the verification failed due to poor image quality."""
        return self.status == VerificationStatus.QUALITY_FAILED

    def is_mismatch(self) -> bool:
        """Check if the verification failed due to identity mismatch."""
        return self.status == VerificationStatus.MISMATCH

    @staticmethod
    def create_successful(
        attempt_id: VerificationAttemptId,
        user_id: PlatformUserId,
        facial_identity_id: FacialIdentityId,
        confidence_score: float,
        liveness_score: float,
        quality_score: float,
        current_time: datetime,
        assessment_session_id: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> "IdentityVerificationAttempt":
        """
        Factory method to create a successful verification attempt.

        Args:
            attempt_id: Unique attempt ID
            user_id: ID of the user
            facial_identity_id: ID of the facial identity profile
            confidence_score: Verification confidence score
            liveness_score: Liveness detection score
            quality_score: Image quality score
            current_time: Current time
            assessment_session_id: Optional assessment session ID
            metadata: Optional metadata

        Returns:
            New successful verification attempt
        """
        return IdentityVerificationAttempt(
            id=attempt_id,
            user_id=user_id,
            facial_identity_id=facial_identity_id,
            attempted_at=current_time,
            status=VerificationStatus.SUCCESS,
            confidence_score=confidence_score,
            liveness_passed=True,
            liveness_score=liveness_score,
            quality_score=quality_score,
            anti_spoof_passed=True,
            assessment_session_id=assessment_session_id,
            metadata=metadata or {},
        )

    @staticmethod
    def create_failed(
        attempt_id: VerificationAttemptId,
        user_id: PlatformUserId,
        facial_identity_id: FacialIdentityId,
        status: VerificationStatus,
        failure_reason: str,
        current_time: datetime,
        liveness_score: float = 0.0,
        quality_score: float = 0.0,
        confidence_score: float = 0.0,
        assessment_session_id: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> "IdentityVerificationAttempt":
        """
        Factory method to create a failed verification attempt.

        Args:
            attempt_id: Unique attempt ID
            user_id: ID of the user
            facial_identity_id: ID of the facial identity profile
            status: Failure status
            failure_reason: Reason for failure
            current_time: Current time
            liveness_score: Liveness detection score
            quality_score: Image quality score
            confidence_score: Verification confidence score
            assessment_session_id: Optional assessment session ID
            metadata: Optional metadata

        Returns:
            New failed verification attempt
        """
        return IdentityVerificationAttempt(
            id=attempt_id,
            user_id=user_id,
            facial_identity_id=facial_identity_id,
            attempted_at=current_time,
            status=status,
            confidence_score=confidence_score,
            liveness_passed=False,
            liveness_score=liveness_score,
            quality_score=quality_score,
            anti_spoof_passed=False,
            assessment_session_id=assessment_session_id,
            failure_reason=failure_reason,
            metadata=metadata or {},
        )
