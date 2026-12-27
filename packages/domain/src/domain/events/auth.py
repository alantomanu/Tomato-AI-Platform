"""Authentication-related domain events."""

from dataclasses import dataclass

from domain.events.base import DomainEvent


@dataclass(frozen=True)
class MagicLinkRequested(DomainEvent):
    """
    Event emitted when a magic link is requested.

    This event triggers the email sending job in the background worker.
    """

    @staticmethod
    def create(
        email: str,
        magic_link_url: str,
        expires_in_minutes: int,
        user_id: str | None = None,
    ) -> "MagicLinkRequested":
        """
        Create a MagicLinkRequested event.

        Args:
            email: Email address to send the magic link to
            magic_link_url: Full URL with magic link token
            expires_in_minutes: Token expiry duration
            user_id: Optional user ID if user exists

        Returns:
            MagicLinkRequested event
        """
        return MagicLinkRequested(
            event_id=DomainEvent.generate_event_id(),
            event_type="auth.magic_link_requested",
            timestamp=DomainEvent.now(),
            aggregate_id=user_id or email,
            payload={
                "email": email,
                "magic_link_url": magic_link_url,
                "expires_in_minutes": expires_in_minutes,
                "user_id": user_id,
            },
        )


@dataclass(frozen=True)
class SessionCreated(DomainEvent):
    """
    Event emitted when authentication session is created.

    Used for audit trail and security monitoring.
    """

    @staticmethod
    def create(
        session_id: str,
        user_id: str,
        role: str,
        device_context: dict | None = None,
        ip_address: str | None = None,
    ) -> "SessionCreated":
        """Create SessionCreated event."""
        return SessionCreated(
            event_id=DomainEvent.generate_event_id(),
            event_type="auth.session_created",
            timestamp=DomainEvent.now(),
            aggregate_id=session_id,
            payload={
                "session_id": session_id,
                "user_id": user_id,
                "role": role,
                "device_context": device_context or {},
                "ip_address": ip_address,
            },
        )


@dataclass(frozen=True)
class SessionRevoked(DomainEvent):
    """
    Event emitted when session is revoked.

    Used for audit trail and downstream revocation propagation.
    """

    @staticmethod
    def create(
        session_id: str,
        user_id: str,
        reason: str = "user_logout",
        revoked_by: str | None = None,
    ) -> "SessionRevoked":
        """Create SessionRevoked event."""
        return SessionRevoked(
            event_id=DomainEvent.generate_event_id(),
            event_type="auth.session_revoked",
            timestamp=DomainEvent.now(),
            aggregate_id=session_id,
            payload={
                "session_id": session_id,
                "user_id": user_id,
                "reason": reason,
                "revoked_by": revoked_by,
            },
        )


@dataclass(frozen=True)
class SuspiciousActivityDetected(DomainEvent):
    """
    Event emitted when suspicious authentication activity is detected.

    Examples:
    - Refresh token replay attempt
    - Device context mismatch
    - Rapid repeated failed attempts
    - Geographic anomaly

    Triggers security alerting and response workflows.
    """

    @staticmethod
    def create(
        session_id: str,
        user_id: str,
        activity_type: str,
        severity: str,
        details: dict,
    ) -> "SuspiciousActivityDetected":
        """
        Create SuspiciousActivityDetected event.

        Args:
            session_id: Affected session ID
            user_id: Affected user ID
            activity_type: Type of suspicious activity (e.g., "replay_detected")
            severity: Severity level ("low", "medium", "high", "critical")
            details: Additional context about the suspicious activity
        """
        return SuspiciousActivityDetected(
            event_id=DomainEvent.generate_event_id(),
            event_type="auth.suspicious_activity_detected",
            timestamp=DomainEvent.now(),
            aggregate_id=session_id,
            payload={
                "session_id": session_id,
                "user_id": user_id,
                "activity_type": activity_type,
                "severity": severity,
                "details": details,
            },
        )


@dataclass(frozen=True)
class RefreshTokenRotated(DomainEvent):
    """
    Event emitted when refresh token is rotated.

    Used for audit trail and security monitoring.
    """

    @staticmethod
    def create(
        session_id: str,
        user_id: str,
        rotation_version: int,
        device_context: dict | None = None,
    ) -> "RefreshTokenRotated":
        """Create RefreshTokenRotated event."""
        return RefreshTokenRotated(
            event_id=DomainEvent.generate_event_id(),
            event_type="auth.refresh_token_rotated",
            timestamp=DomainEvent.now(),
            aggregate_id=session_id,
            payload={
                "session_id": session_id,
                "user_id": user_id,
                "rotation_version": rotation_version,
                "device_context": device_context or {},
            },
        )


@dataclass(frozen=True)
class AuthenticationFailed(DomainEvent):
    """
    Event emitted when authentication attempt fails.

    Used for rate limiting, anomaly detection, and security monitoring.
    """

    @staticmethod
    def create(
        email: str | None,
        failure_reason: str,
        failure_type: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> "AuthenticationFailed":
        """
        Create AuthenticationFailed event.

        Args:
            email: Email if available
            failure_reason: Human-readable failure reason
            failure_type: Categorized failure type (e.g., "expired_token", "invalid_token")
            ip_address: Client IP address
            user_agent: Client user agent
        """
        return AuthenticationFailed(
            event_id=DomainEvent.generate_event_id(),
            event_type="auth.authentication_failed",
            timestamp=DomainEvent.now(),
            aggregate_id=email or "unknown",
            payload={
                "email": email,
                "failure_reason": failure_reason,
                "failure_type": failure_type,
                "ip_address": ip_address,
                "user_agent": user_agent,
            },
        )


__all__ = [
    "MagicLinkRequested",
    "SessionCreated",
    "SessionRevoked",
    "SuspiciousActivityDetected",
    "RefreshTokenRotated",
    "AuthenticationFailed",
]
