"""Repository interfaces for domain entities."""

from domain.repositories.auth_repository import MagicLinkRepository
from domain.repositories.auth_repository import SessionRepository as AuthSessionRepository
from domain.repositories.facial_identity_repository import (
    FacialIdentityRepository,
    IdentityVerificationRepository,
)
from domain.repositories.invitation_repository import InvitationRepository
from domain.repositories.platform_user_repository import PlatformUserRepository

__all__ = [
    "PlatformUserRepository",
    "MagicLinkRepository",
    "AuthSessionRepository",
    "InvitationRepository",
    "FacialIdentityRepository",
    "IdentityVerificationRepository",
]
