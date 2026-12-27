"""Audit logging service for identity verification operations."""

import logging
from datetime import datetime

from domain.entities.facial_identity import VerificationStatus

logger = logging.getLogger(__name__)


class IdentityAuditLogger:
    """
    Audit logger for identity verification and invitation operations.

    Records security-sensitive operations for compliance and monitoring.
    CRITICAL: Never log biometric data or sensitive personal information.
    """

    @staticmethod
    async def log_invitation_created(
        invitation_id: str,
        email: str,
        role: str,
        invited_by: str,
        expires_at: datetime,
    ) -> None:
        """Log invitation creation event."""
        logger.info(
            "Invitation created",
            extra={
                "event_type": "invitation_created",
                "invitation_id": invitation_id,
                "email": email,
                "role": role,
                "invited_by": invited_by,
                "expires_at": expires_at.isoformat(),
                "security_event": True,
            },
        )

    @staticmethod
    async def log_invitation_accepted(
        invitation_id: str,
        email: str,
        user_id: str,
        accepted_at: datetime,
    ) -> None:
        """Log invitation acceptance event."""
        logger.info(
            "Invitation accepted - user registered",
            extra={
                "event_type": "invitation_accepted",
                "invitation_id": invitation_id,
                "email": email,
                "user_id": user_id,
                "accepted_at": accepted_at.isoformat(),
                "security_event": True,
            },
        )

    @staticmethod
    async def log_invitation_revoked(
        invitation_id: str,
        email: str,
        revoked_by: str,
        reason: str | None,
        revoked_at: datetime,
    ) -> None:
        """Log invitation revocation event."""
        logger.warning(
            "Invitation revoked",
            extra={
                "event_type": "invitation_revoked",
                "invitation_id": invitation_id,
                "email": email,
                "revoked_by": revoked_by,
                "reason": reason or "not_specified",
                "revoked_at": revoked_at.isoformat(),
                "security_event": True,
            },
        )

    @staticmethod
    async def log_facial_enrollment_started(
        user_id: str,
        timestamp: datetime,
    ) -> None:
        """Log facial enrollment start."""
        logger.info(
            "Facial enrollment started",
            extra={
                "event_type": "facial_enrollment_started",
                "user_id": user_id,
                "timestamp": timestamp.isoformat(),
                "security_event": True,
            },
        )

    @staticmethod
    async def log_facial_enrollment_success(
        profile_id: str,
        user_id: str,
        quality_score: float,
        enrolled_at: datetime,
    ) -> None:
        """Log successful facial enrollment."""
        logger.info(
            "Facial enrollment successful",
            extra={
                "event_type": "facial_enrollment_success",
                "profile_id": profile_id,
                "user_id": user_id,
                "quality_score": quality_score,
                "enrolled_at": enrolled_at.isoformat(),
                "security_event": True,
            },
        )

    @staticmethod
    async def log_facial_enrollment_failed(
        user_id: str,
        reason: str,
        quality_score: float,
        timestamp: datetime,
    ) -> None:
        """Log failed facial enrollment attempt."""
        logger.warning(
            "Facial enrollment failed",
            extra={
                "event_type": "facial_enrollment_failed",
                "user_id": user_id,
                "reason": reason,
                "quality_score": quality_score,
                "timestamp": timestamp.isoformat(),
                "security_event": True,
            },
        )

    @staticmethod
    async def log_identity_verification_started(
        user_id: str,
        assessment_session_id: str | None,
        timestamp: datetime,
    ) -> None:
        """Log identity verification attempt start."""
        logger.info(
            "Identity verification started",
            extra={
                "event_type": "identity_verification_started",
                "user_id": user_id,
                "assessment_session_id": assessment_session_id,
                "timestamp": timestamp.isoformat(),
                "security_event": True,
            },
        )

    @staticmethod
    async def log_identity_verification_success(
        verification_id: str,
        user_id: str,
        facial_identity_id: str,
        confidence_score: float,
        liveness_score: float,
        quality_score: float,
        assessment_session_id: str | None,
        verified_at: datetime,
    ) -> None:
        """Log successful identity verification."""
        logger.info(
            "Identity verification successful",
            extra={
                "event_type": "identity_verification_success",
                "verification_id": verification_id,
                "user_id": user_id,
                "facial_identity_id": facial_identity_id,
                "confidence_score": confidence_score,
                "liveness_score": liveness_score,
                "quality_score": quality_score,
                "assessment_session_id": assessment_session_id,
                "verified_at": verified_at.isoformat(),
                "security_event": True,
            },
        )

    @staticmethod
    async def log_identity_verification_failed(
        verification_id: str,
        user_id: str,
        status: VerificationStatus,
        failure_reason: str,
        confidence_score: float,
        liveness_score: float,
        quality_score: float,
        assessment_session_id: str | None,
        failed_at: datetime,
    ) -> None:
        """Log failed identity verification attempt."""
        logger.warning(
            "Identity verification failed",
            extra={
                "event_type": "identity_verification_failed",
                "verification_id": verification_id,
                "user_id": user_id,
                "status": status.value,
                "failure_reason": failure_reason,
                "confidence_score": confidence_score,
                "liveness_score": liveness_score,
                "quality_score": quality_score,
                "assessment_session_id": assessment_session_id,
                "failed_at": failed_at.isoformat(),
                "security_event": True,
            },
        )

    @staticmethod
    async def log_liveness_check_failed(
        verification_id: str,
        user_id: str,
        liveness_score: float,
        assessment_session_id: str | None,
        failed_at: datetime,
    ) -> None:
        """Log liveness check failure (potential photo/video attack)."""
        logger.error(
            "Liveness check failed - potential presentation attack",
            extra={
                "event_type": "liveness_check_failed",
                "verification_id": verification_id,
                "user_id": user_id,
                "liveness_score": liveness_score,
                "assessment_session_id": assessment_session_id,
                "failed_at": failed_at.isoformat(),
                "security_event": True,
                "alert_severity": "high",
            },
        )

    @staticmethod
    async def log_anti_spoof_triggered(
        verification_id: str,
        user_id: str,
        spoof_indicators: dict,
        assessment_session_id: str | None,
        detected_at: datetime,
    ) -> None:
        """Log anti-spoof detection trigger (potential spoof attempt)."""
        logger.error(
            "Anti-spoof detection triggered - potential spoofing attempt",
            extra={
                "event_type": "anti_spoof_triggered",
                "verification_id": verification_id,
                "user_id": user_id,
                "spoof_indicators": spoof_indicators,
                "assessment_session_id": assessment_session_id,
                "detected_at": detected_at.isoformat(),
                "security_event": True,
                "alert_severity": "critical",
            },
        )

    @staticmethod
    async def log_identity_mismatch(
        verification_id: str,
        user_id: str,
        confidence_score: float,
        assessment_session_id: str | None,
        detected_at: datetime,
    ) -> None:
        """Log identity mismatch detection (wrong person attempting assessment)."""
        logger.error(
            "Identity mismatch detected - unauthorized person attempting access",
            extra={
                "event_type": "identity_mismatch",
                "verification_id": verification_id,
                "user_id": user_id,
                "confidence_score": confidence_score,
                "assessment_session_id": assessment_session_id,
                "detected_at": detected_at.isoformat(),
                "security_event": True,
                "alert_severity": "critical",
            },
        )

    @staticmethod
    async def log_profile_suspended(
        profile_id: str,
        user_id: str,
        failed_count: int,
        suspended_at: datetime,
    ) -> None:
        """Log facial identity profile suspension due to failed attempts."""
        logger.error(
            "Facial identity profile suspended - too many failed verifications",
            extra={
                "event_type": "profile_suspended",
                "profile_id": profile_id,
                "user_id": user_id,
                "failed_verification_count": failed_count,
                "suspended_at": suspended_at.isoformat(),
                "security_event": True,
                "alert_severity": "high",
            },
        )

    @staticmethod
    async def log_temporary_lockout(
        user_id: str,
        recent_failures: int,
        lockout_at: datetime,
    ) -> None:
        """Log temporary lockout due to rapid failed attempts."""
        logger.error(
            "User temporarily locked out - rapid verification failures",
            extra={
                "event_type": "temporary_lockout",
                "user_id": user_id,
                "recent_failure_count": recent_failures,
                "lockout_at": lockout_at.isoformat(),
                "lockout_duration_minutes": 15,
                "security_event": True,
                "alert_severity": "high",
            },
        )

    @staticmethod
    async def log_unauthorized_invitation_attempt(
        user_id: str,
        user_role: str,
        attempted_at: datetime,
    ) -> None:
        """Log unauthorized invitation creation attempt."""
        logger.warning(
            "Unauthorized invitation creation attempt",
            extra={
                "event_type": "unauthorized_invitation_attempt",
                "user_id": user_id,
                "user_role": user_role,
                "attempted_at": attempted_at.isoformat(),
                "security_event": True,
            },
        )
