"""Tenant member (platform user) aggregate."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

from domain.value_objects import PlatformUserId


class PlatformUserStatus(StrEnum):
    """Account status for a tenant member."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


@dataclass
class PlatformUser:
    """Tenant-scoped operator or end-user account."""

    id: PlatformUserId
    name: str
    email: str
    status: PlatformUserStatus
    created_at: datetime

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("PlatformUser name cannot be empty")
        if not self.email or "@" not in self.email:
            raise ValueError("PlatformUser must have a valid email")

    def suspend(self) -> None:
        if self.status == PlatformUserStatus.INACTIVE:
            raise ValueError("Cannot suspend an inactive platform user member")
        self.status = PlatformUserStatus.SUSPENDED

    def activate(self) -> None:
        self.status = PlatformUserStatus.ACTIVE

    def deactivate(self) -> None:
        self.status = PlatformUserStatus.INACTIVE

    def is_active(self) -> bool:
        return self.status == PlatformUserStatus.ACTIVE

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, PlatformUser):
            return False
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)
