"""Authentication entities for the full stack developer platform."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any

from domain.value_objects.identifiers import PlatformUserId


class UserRole(StrEnum):
    """User roles for authorization."""

    ADMIN = "admin"
    MEMBER = "member"


class SessionStatus(StrEnum):
    """Status of an authentication session."""

    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"


@dataclass(frozen=True)
class SessionId:
    """Value object for session identifiers."""

    value: str

    def __post_init__(self) -> None:
        """Validate session ID."""
        if not self.value or not self.value.strip():
            raise ValueError("Session ID cannot be empty")


@dataclass(frozen=True)
class MagicLinkToken:
    """Value object for magic link tokens."""

    value: str

    def __post_init__(self) -> None:
        """Validate token."""
        if not self.value or not self.value.strip():
            raise ValueError("Magic link token cannot be empty")
        if len(self.value) < 32:
            raise ValueError("Magic link token must be at least 32 characters")


@dataclass
class MagicLink:
    """
    Magic link entity for passwordless authentication.

    Business rules:
    - Tokens are single-use only
    - Tokens expire after a short duration
    - Tokens must be cryptographically secure
    """

    token_hash: str
    email: str
    created_at: datetime
    expires_at: datetime
    used: bool = False
    used_at: datetime | None = None
    user_id: PlatformUserId | None = None
    #: Normalized ``scheme://host[:port]`` where the link was requested; verify must match.
    request_origin: str | None = None
    #: Browser / client snapshot at request time (normalized UA, platform, hints, IP hash).
    request_device_fingerprint: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        """Validate magic link invariants."""
        if not self.email or "@" not in self.email:
            raise ValueError("Magic link must have a valid email")
        if self.expires_at <= self.created_at:
            raise ValueError("Expiration must be after creation time")
        if not self.token_hash or not self.token_hash.strip():
            raise ValueError("Token hash cannot be empty")

    def is_valid(self, current_time: datetime) -> bool:
        """
        Check if the magic link is valid.

        Business rules:
        - Must not be expired
        - Must not have been used
        - Current time must be before expiration

        Args:
            current_time: Current time to check against

        Returns:
            True if the link is still valid
        """
        if self.used:
            return False
        if current_time >= self.expires_at:
            return False
        return True

    def mark_as_used(self, current_time: datetime) -> None:
        """
        Mark the magic link as used.

        Business rule: Can only mark as used once.

        Args:
            current_time: Time when the link was used

        Raises:
            ValueError: If link is already used or expired
        """
        if self.used:
            raise ValueError("Magic link has already been used")
        if not self.is_valid(current_time):
            raise ValueError("Cannot mark an invalid or expired link as used")

        self.used = True
        self.used_at = current_time

    def is_expired(self, current_time: datetime) -> bool:
        """Check if the magic link has expired."""
        return current_time >= self.expires_at


@dataclass
class DeviceContext:
    """
    Device/session context for binding sessions to client environments.

    This is a practical browser-compatible security control.
    NOT absolute hardware-bound identity, but anomaly detection aid.
    """

    session_binding_id: str
    normalized_user_agent: str | None = None
    platform: str | None = None
    client_hints: dict[str, str] | None = None
    risk_score: float = 0.0
    metadata: dict[str, str] | None = None

    def __post_init__(self) -> None:
        """Validate device context."""
        if not self.session_binding_id or not self.session_binding_id.strip():
            raise ValueError("Session binding ID cannot be empty")
        if self.risk_score < 0.0 or self.risk_score > 1.0:
            raise ValueError("Risk score must be between 0.0 and 1.0")


@dataclass
class AuthSession:
    """
    Authentication session entity.

    Business rules:
    - Sessions can be revoked server-side
    - Sessions have expiration times
    - Sessions are linked to users and their roles
    - Refresh tokens are rotated on each refresh
    - Device/session context is bound for anomaly detection
    - Replay of old refresh tokens triggers session revocation
    """

    id: SessionId
    user_id: PlatformUserId
    role: UserRole
    created_at: datetime
    expires_at: datetime
    refresh_token_hash: str | None = None
    device_context: DeviceContext | None = None
    status: SessionStatus = SessionStatus.ACTIVE
    revoked_at: datetime | None = None
    last_activity: datetime | None = None
    last_rotated_at: datetime | None = None
    suspicious_at: datetime | None = None
    rotation_version: int = 0

    def __post_init__(self) -> None:
        """Validate session invariants."""
        if self.expires_at <= self.created_at:
            raise ValueError("Session expiration must be after creation time")
        if self.status == SessionStatus.REVOKED and self.revoked_at is None:
            raise ValueError("Revoked session must have revocation time")

    def is_valid(self, current_time: datetime) -> bool:
        """
        Check if session is valid.

        Business rules:
        - Session must be active (not revoked)
        - Session must not be expired
        - Session must not be marked suspicious

        Args:
            current_time: Current time to check against

        Returns:
            True if session is valid
        """
        if self.status != SessionStatus.ACTIVE:
            return False
        if current_time >= self.expires_at:
            return False
        if self.suspicious_at is not None:
            return False
        return True

    def revoke(self, current_time: datetime) -> None:
        """
        Revoke the session.

        Business rule: Can only revoke active sessions.

        Args:
            current_time: Time when session was revoked

        Raises:
            ValueError: If session is already revoked or expired
        """
        if self.status == SessionStatus.REVOKED:
            raise ValueError("Session is already revoked")
        if self.status == SessionStatus.EXPIRED:
            raise ValueError("Cannot revoke an expired session")

        self.status = SessionStatus.REVOKED
        self.revoked_at = current_time

    def update_activity(self, current_time: datetime) -> None:
        """
        Update last activity timestamp.

        Args:
            current_time: Current activity time

        Raises:
            ValueError: If session is not valid
        """
        if not self.is_valid(current_time):
            raise ValueError("Cannot update activity on invalid session")

        self.last_activity = current_time

    def is_expired(self, current_time: datetime) -> bool:
        """Check if session has expired."""
        return current_time >= self.expires_at

    def mark_suspicious(self, current_time: datetime, reason: str = "unknown") -> None:
        """
        Mark session as suspicious (e.g., replay detection, device mismatch).

        Business rule: Suspicious sessions should be revoked.

        Args:
            current_time: Time when session was marked suspicious
            reason: Reason for marking suspicious
        """
        self.suspicious_at = current_time
        self.revoke(current_time)

    def rotate_refresh_token(
        self,
        new_refresh_token_hash: str,
        current_time: datetime
    ) -> None:
        """
        Rotate the refresh token.

        Business rules:
        - Invalidates previous refresh token
        - Increments rotation version
        - Updates last rotation timestamp

        Args:
            new_refresh_token_hash: Hash of new refresh token
            current_time: Time of rotation

        Raises:
            ValueError: If session is not valid
        """
        if not self.is_valid(current_time):
            raise ValueError("Cannot rotate token on invalid session")

        self.refresh_token_hash = new_refresh_token_hash
        self.rotation_version += 1
        self.last_rotated_at = current_time
        self.last_activity = current_time

    def validate_device_context(self, request_context: DeviceContext) -> bool:
        """
        Validate device/session context matches original binding.

        This is a practical anomaly detection control, not absolute proof.

        Args:
            request_context: Device context from current request

        Returns:
            True if context matches acceptably
        """
        if not self.device_context:
            return True

        if self.device_context.session_binding_id != request_context.session_binding_id:
            return False

        if (self.device_context.normalized_user_agent and
            request_context.normalized_user_agent and
            self.device_context.normalized_user_agent != request_context.normalized_user_agent):
            return False

        if (self.device_context.platform and
            request_context.platform and
            self.device_context.platform != request_context.platform):
            return False

        return True


@dataclass(frozen=True)
class TenantOperatorBrowserSession:
    """Active portal sign-in row for tenant-scoped listing and revocation."""

    session_id: str
    member_id: str
    member_email: str
    member_display_name: str
    created_at: datetime
    expires_at: datetime
    last_activity_at: datetime | None
