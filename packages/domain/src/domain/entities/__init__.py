"""Domain entities with identity and business behavior."""

from domain.entities.auth import (
    AuthSession,
    MagicLink,
    MagicLinkToken,
    SessionId,
    UserRole,
)
from domain.entities.auth import (
    SessionStatus as AuthSessionStatus,
)
from domain.entities.facial_identity import (
    FacialIdentityId,
    FacialIdentityProfile,
    FacialIdentityStatus,
    IdentityVerificationAttempt,
    VerificationAttemptId,
    VerificationStatus,
)
from domain.entities.invitation import (
    Invitation,
    InvitationId,
    InvitationStatus,
    InvitationToken,
    InviteeRole,
)
from domain.entities.platform_user import PlatformUser, PlatformUserStatus

__all__ = [
    "PlatformUser",
    "PlatformUserStatus",
    "AuthSession",
    "MagicLink",
    "MagicLinkToken",
    "SessionId",
    "AuthSessionStatus",
    "UserRole",
    "Invitation",
    "InvitationId",
    "InvitationToken",
    "InvitationStatus",
    "InviteeRole",
    "FacialIdentityProfile",
    "FacialIdentityId",
    "FacialIdentityStatus",
    "IdentityVerificationAttempt",
    "VerificationAttemptId",
    "VerificationStatus",
]
