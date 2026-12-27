"""
Enhanced audit logger for authentication security events.

Provides structured logging for all authentication-related operations
with correlation IDs for distributed tracing.
"""

import logging
from datetime import datetime

from observability.correlation import CorrelationContext

logger = logging.getLogger(__name__)


class AuditLogger:
    """
    Audit logger for authentication security events.

    All security-sensitive operations should be logged through this service
    to ensure consistent format, correlation tracking, and appropriate detail.
    """

    def __init__(self, logger_name: str = "auth.audit") -> None:
        """Initialize audit logger."""
        self._logger = logging.getLogger(logger_name)

    async def log_magic_link_requested(
        self,
        email: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        """Log magic link request."""
        context = CorrelationContext.current()
        self._logger.info(
            "Magic link requested",
            extra={
                "event_type": "magic_link_requested",
                "email": email,
                "ip_address": ip_address,
                "user_agent": user_agent,
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_magic_link_sent(
        self,
        platform_user_id: str,
        email: str,
        token_id: str,
        expires_at: datetime,
    ) -> None:
        """Log magic link sent successfully."""
        context = CorrelationContext.current()
        self._logger.info(
            "Magic link sent",
            extra={
                "event_type": "magic_link_sent",
                "platform_user_id": platform_user_id,
                "email": email,
                "token_id": token_id,
                "expires_at": expires_at.isoformat(),
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_login_success(
        self,
        platform_user_id: str,
        session_id: str,
        method: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        """Log successful login."""
        context = CorrelationContext.current()
        self._logger.info(
            "Login successful",
            extra={
                "event_type": "login_success",
                "platform_user_id": platform_user_id,
                "session_id": session_id,
                "method": method,
                "ip_address": ip_address,
                "user_agent": user_agent,
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_login_failed(
        self,
        email: str,
        reason: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        """Log failed login attempt."""
        context = CorrelationContext.current()
        self._logger.warning(
            "Login failed",
            extra={
                "event_type": "login_failed",
                "email": email,
                "reason": reason,
                "ip_address": ip_address,
                "user_agent": user_agent,
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_refresh_success(
        self,
        session_id: str,
        user_id: str,
        rotation_version: int,
        device_context: dict,
    ) -> None:
        """Log successful token refresh."""
        context = CorrelationContext.current()
        self._logger.info(
            "Token refresh successful",
            extra={
                "event_type": "refresh_success",
                "session_id": session_id,
                "user_id": user_id,
                "rotation_version": rotation_version,
                "device_context": device_context,
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_refresh_failure(
        self,
        reason: str,
        refresh_token_hash: str,
        device_context: dict,
    ) -> None:
        """Log failed refresh attempt."""
        context = CorrelationContext.current()
        self._logger.warning(
            "Token refresh failed",
            extra={
                "event_type": "refresh_failed",
                "reason": reason,
                "refresh_token_hash_prefix": refresh_token_hash[:16],  # Only log prefix
                "device_context": device_context,
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_replay_detected(
        self,
        session_id: str,
        user_id: str,
        refresh_token_hash: str,
    ) -> None:
        """Log critical security event: replay detected."""
        context = CorrelationContext.current()
        self._logger.error(
            "SECURITY ALERT: Token replay detected",
            extra={
                "event_type": "replay_detected",
                "severity": "critical",
                "session_id": session_id,
                "user_id": user_id,
                "refresh_token_hash_prefix": refresh_token_hash[:16],
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_device_mismatch(
        self,
        session_id: str,
        user_id: str,
        mismatch_reason: str,
    ) -> None:
        """Log security event: device context mismatch."""
        context = CorrelationContext.current()
        self._logger.warning(
            "SECURITY ALERT: Device context mismatch",
            extra={
                "event_type": "device_mismatch",
                "severity": "high",
                "session_id": session_id,
                "user_id": user_id,
                "mismatch_reason": mismatch_reason,
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_session_created(
        self,
        session_id: str,
        user_id: str,
        role: str,
        expires_at: datetime,
        device_context: dict | None = None,
    ) -> None:
        """Log session creation."""
        context = CorrelationContext.current()
        self._logger.info(
            "Session created",
            extra={
                "event_type": "session_created",
                "session_id": session_id,
                "user_id": user_id,
                "role": role,
                "expires_at": expires_at.isoformat(),
                "device_context": device_context,
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_logout(
        self,
        session_id: str,
        user_id: str,
        reason: str = "user_initiated",
    ) -> None:
        """Log logout/session revocation."""
        context = CorrelationContext.current()
        self._logger.info(
            "Logout/session revoked",
            extra={
                "event_type": "logout",
                "session_id": session_id,
                "user_id": user_id,
                "reason": reason,
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

    async def log_suspicious_activity(
        self,
        session_id: str,
        user_id: str,
        activity_type: str,
        severity: str,
        details: dict,
    ) -> None:
        """Log suspicious activity detection."""
        context = CorrelationContext.current()
        self._logger.warning(
            f"SECURITY ALERT: Suspicious activity - {activity_type}",
            extra={
                "event_type": "suspicious_activity",
                "severity": severity,
                "session_id": session_id,
                "user_id": user_id,
                "activity_type": activity_type,
                "details": details,
                **context.to_dict(),
                "timestamp": datetime.utcnow().isoformat(),
            },
        )


__all__ = ["AuditLogger"]
