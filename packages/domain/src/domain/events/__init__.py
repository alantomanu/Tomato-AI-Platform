"""Domain events representing significant business occurrences."""

from domain.events.auth import MagicLinkRequested
from domain.events.base import DomainEvent
from domain.events.facial_identity import (
    AntiSpoofDetectionTriggered,
    FacialIdentityEnrolled,
    FacialIdentityReactivated,
    FacialIdentityRevoked,
    FacialIdentitySuspended,
    IdentityMismatchDetected,
    IdentityVerificationFailed,
    IdentityVerificationSucceeded,
    LivenessCheckFailed,
)
from domain.events.invitation import (
    InvitationAccepted,
    InvitationCreated,
    InvitationExpired,
    InvitationRevoked,
    InvitationSent,
)

__all__ = [
    "DomainEvent",
    "MagicLinkRequested",
    "InvitationCreated",
    "InvitationSent",
    "InvitationAccepted",
    "InvitationRevoked",
    "InvitationExpired",
    "FacialIdentityEnrolled",
    "FacialIdentitySuspended",
    "FacialIdentityReactivated",
    "FacialIdentityRevoked",
    "IdentityVerificationSucceeded",
    "IdentityVerificationFailed",
    "IdentityMismatchDetected",
    "LivenessCheckFailed",
    "AntiSpoofDetectionTriggered",
]
