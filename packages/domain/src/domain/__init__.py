"""Domain layer: entities, value objects, events, repository ports, and rules."""

from domain.entities import (
    PlatformUser,
    PlatformUserStatus,
)
from domain.events import (
    DomainEvent,
    MagicLinkRequested,
)
from domain.repositories import (
    PlatformUserRepository,
)
from domain.rules import (
    IdentityVerificationRules,
    InvitationRules,
)
from domain.value_objects import (
    Percentage,
    PlatformUserId,
    Score,
)

__all__ = [
    "PlatformUserId",
    "Score",
    "Percentage",
    "PlatformUser",
    "PlatformUserStatus",
    "DomainEvent",
    "MagicLinkRequested",
    "PlatformUserRepository",
    "InvitationRules",
    "IdentityVerificationRules",
]

__version__ = "0.1.0"
