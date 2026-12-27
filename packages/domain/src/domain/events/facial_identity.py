"""Domain events for facial identity and verification lifecycle."""

from dataclasses import dataclass
from datetime import datetime

from domain.events.base import DomainEvent


@dataclass(frozen=True)
class FacialIdentityEnrolled(DomainEvent):
    """Event emitted when a user's facial identity is enrolled."""

    facial_identity_id: str
    user_id: str
    enrolled_at: datetime
    enrollment_quality_score: float
    metadata: dict[str, str] | None = None

    @property
    def event_type(self) -> str:
        """Get event type."""
        return "FacialIdentityEnrolled"

    @property
    def aggregate_id(self) -> str:
        """Get aggregate ID (facial identity ID)."""
        return self.facial_identity_id


@dataclass(frozen=True)
class FacialIdentitySuspended(DomainEvent):
    """Event emitted when a facial identity profile is suspended."""

    facial_identity_id: str
    user_id: str
    suspended_at: datetime
    reason: str | None = None

    @property
    def event_type(self) -> str:
        """Get event type."""
        return "FacialIdentitySuspended"

    @property
    def aggregate_id(self) -> str:
        """Get aggregate ID (facial identity ID)."""
        return self.facial_identity_id


@dataclass(frozen=True)
class FacialIdentityReactivated(DomainEvent):
    """Event emitted when a suspended facial identity profile is reactivated."""

    facial_identity_id: str
    user_id: str
    reactivated_at: datetime

    @property
    def event_type(self) -> str:
        """Get event type."""
        return "FacialIdentityReactivated"

    @property
    def aggregate_id(self) -> str:
        """Get aggregate ID (facial identity ID)."""
        return self.facial_identity_id


@dataclass(frozen=True)
class FacialIdentityRevoked(DomainEvent):
    """Event emitted when a facial identity profile is revoked."""

    facial_identity_id: str
    user_id: str
    revoked_at: datetime
    reason: str | None = None

    @property
    def event_type(self) -> str:
        """Get event type."""
        return "FacialIdentityRevoked"

    @property
    def aggregate_id(self) -> str:
        """Get aggregate ID (facial identity ID)."""
        return self.facial_identity_id


@dataclass(frozen=True)
class IdentityVerificationSucceeded(DomainEvent):
    """Event emitted when identity verification succeeds."""

    verification_attempt_id: str
    user_id: str
    facial_identity_id: str
    verified_at: datetime
    confidence_score: float
    liveness_score: float
    assessment_session_id: str | None = None

    @property
    def event_type(self) -> str:
        """Get event type."""
        return "IdentityVerificationSucceeded"

    @property
    def aggregate_id(self) -> str:
        """Get aggregate ID (verification attempt ID)."""
        return self.verification_attempt_id


@dataclass(frozen=True)
class IdentityVerificationFailed(DomainEvent):
    """Event emitted when identity verification fails."""

    verification_attempt_id: str
    user_id: str
    facial_identity_id: str
    failed_at: datetime
    failure_status: str
    failure_reason: str
    assessment_session_id: str | None = None

    @property
    def event_type(self) -> str:
        """Get event type."""
        return "IdentityVerificationFailed"

    @property
    def aggregate_id(self) -> str:
        """Get aggregate ID (verification attempt ID)."""
        return self.verification_attempt_id


@dataclass(frozen=True)
class IdentityMismatchDetected(DomainEvent):
    """Event emitted when identity mismatch is detected during verification."""

    verification_attempt_id: str
    user_id: str
    facial_identity_id: str
    detected_at: datetime
    confidence_score: float
    assessment_session_id: str | None = None

    @property
    def event_type(self) -> str:
        """Get event type."""
        return "IdentityMismatchDetected"

    @property
    def aggregate_id(self) -> str:
        """Get aggregate ID (verification attempt ID)."""
        return self.verification_attempt_id


@dataclass(frozen=True)
class LivenessCheckFailed(DomainEvent):
    """Event emitted when liveness detection fails."""

    verification_attempt_id: str
    user_id: str
    facial_identity_id: str
    failed_at: datetime
    liveness_score: float
    assessment_session_id: str | None = None

    @property
    def event_type(self) -> str:
        """Get event type."""
        return "LivenessCheckFailed"

    @property
    def aggregate_id(self) -> str:
        """Get aggregate ID (verification attempt ID)."""
        return self.verification_attempt_id


@dataclass(frozen=True)
class AntiSpoofDetectionTriggered(DomainEvent):
    """Event emitted when anti-spoof detection is triggered."""

    verification_attempt_id: str
    user_id: str
    facial_identity_id: str
    detected_at: datetime
    spoof_indicators: dict[str, bool]
    assessment_session_id: str | None = None

    @property
    def event_type(self) -> str:
        """Get event type."""
        return "AntiSpoofDetectionTriggered"

    @property
    def aggregate_id(self) -> str:
        """Get aggregate ID (verification attempt ID)."""
        return self.verification_attempt_id
