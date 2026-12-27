"""Business rules for facial identity verification."""

from domain.entities.facial_identity import (
    FacialIdentityProfile,
    IdentityVerificationAttempt,
    VerificationStatus,
)


class IdentityVerificationRules:
    """Business rules for facial identity verification."""

    MIN_CONFIDENCE_SCORE = 0.85
    MIN_LIVENESS_SCORE = 0.80
    MIN_QUALITY_SCORE = 0.70
    MIN_ENROLLMENT_QUALITY = 0.75
    MAX_FAILED_ATTEMPTS_BEFORE_SUSPENSION = 5
    MAX_FAILED_ATTEMPTS_BEFORE_LOCKOUT = 10

    @staticmethod
    def validate_enrollment_quality(quality_score: float) -> None:
        """
        Validate that enrollment quality meets minimum threshold.

        Business rule: Facial enrollment must meet minimum quality standards.

        Args:
            quality_score: Quality score from enrollment

        Raises:
            ValueError: If quality is insufficient
        """
        if quality_score < IdentityVerificationRules.MIN_ENROLLMENT_QUALITY:
            raise ValueError(
                f"Enrollment quality {quality_score:.2f} below minimum "
                f"{IdentityVerificationRules.MIN_ENROLLMENT_QUALITY:.2f}. "
                "Please capture a clearer image with good lighting."
            )

    @staticmethod
    def validate_verification_scores(
        confidence_score: float,
        liveness_score: float,
        quality_score: float,
    ) -> tuple[bool, str]:
        """
        Validate verification scores against thresholds.

        Business rules:
        - Confidence score must meet threshold
        - Liveness detection must pass
        - Image quality must be sufficient

        Args:
            confidence_score: Confidence score from facial matching
            liveness_score: Liveness detection score
            quality_score: Image quality score

        Returns:
            Tuple of (is_valid, failure_reason)
        """
        if quality_score < IdentityVerificationRules.MIN_QUALITY_SCORE:
            return False, f"Image quality too low ({quality_score:.2f}). Please ensure good lighting and camera focus."

        if liveness_score < IdentityVerificationRules.MIN_LIVENESS_SCORE:
            return False, "Liveness detection failed. Please ensure you are physically present and not using a photo or video."

        if confidence_score < IdentityVerificationRules.MIN_CONFIDENCE_SCORE:
            return False, f"Identity verification failed. Confidence score {confidence_score:.2f} below threshold."

        return True, ""

    @staticmethod
    def determine_verification_status(
        confidence_score: float,
        liveness_score: float,
        quality_score: float,
        liveness_passed: bool,
        anti_spoof_passed: bool,
    ) -> VerificationStatus:
        """
        Determine the overall verification status based on scores and checks.

        Args:
            confidence_score: Confidence score from facial matching
            liveness_score: Liveness detection score
            quality_score: Image quality score
            liveness_passed: Whether liveness check passed
            anti_spoof_passed: Whether anti-spoof check passed

        Returns:
            Verification status
        """
        if quality_score < IdentityVerificationRules.MIN_QUALITY_SCORE:
            return VerificationStatus.QUALITY_FAILED

        if not liveness_passed or liveness_score < IdentityVerificationRules.MIN_LIVENESS_SCORE:
            return VerificationStatus.LIVENESS_FAILED

        if not anti_spoof_passed:
            return VerificationStatus.LIVENESS_FAILED

        if confidence_score < IdentityVerificationRules.MIN_CONFIDENCE_SCORE:
            return VerificationStatus.MISMATCH

        return VerificationStatus.SUCCESS

    @staticmethod
    def should_suspend_profile(profile: FacialIdentityProfile) -> bool:
        """
        Check if a facial identity profile should be suspended due to failed attempts.

        Business rule: Suspend profile after too many failed verification attempts.

        Args:
            profile: Facial identity profile

        Returns:
            True if profile should be suspended
        """
        return profile.failed_verification_count >= IdentityVerificationRules.MAX_FAILED_ATTEMPTS_BEFORE_SUSPENSION

    @staticmethod
    def should_lockout_user(recent_failed_attempts: int) -> bool:
        """
        Check if a user should be temporarily locked out.

        Business rule: Temporary lockout after too many consecutive failed attempts.

        Args:
            recent_failed_attempts: Number of recent failed attempts

        Returns:
            True if user should be locked out
        """
        return recent_failed_attempts >= IdentityVerificationRules.MAX_FAILED_ATTEMPTS_BEFORE_LOCKOUT

    @staticmethod
    def can_attempt_verification(profile: FacialIdentityProfile) -> tuple[bool, str]:
        """
        Check if verification can be attempted with the given profile.

        Business rules:
        - Profile must be active
        - Profile must not be suspended or revoked

        Args:
            profile: Facial identity profile

        Returns:
            Tuple of (can_attempt, reason_if_not)
        """
        if not profile.is_active():
            return False, f"Facial identity profile is {profile.status.value}"

        if profile.should_suspend_due_to_failures():
            return False, "Too many failed verification attempts. Profile suspended."

        return True, ""

    @staticmethod
    def validate_anti_spoof_signals(metadata: dict) -> bool:
        """
        Validate anti-spoofing signals from verification metadata.

        Business rule: Multiple signals must indicate real presence, not presentation attack.

        Args:
            metadata: Verification metadata containing anti-spoof signals

        Returns:
            True if anti-spoof checks pass
        """
        required_signals = [
            "depth_map_present",
            "motion_detected",
            "texture_analysis_passed",
        ]

        for signal in required_signals:
            if not metadata.get(signal, False):
                return False

        return True

    @staticmethod
    def is_retry_allowed(attempt: IdentityVerificationAttempt, retry_count: int, max_retries: int = 3) -> bool:
        """
        Check if retry is allowed after a failed verification.

        Business rule: Limited retries allowed for quality and liveness failures.

        Args:
            attempt: Failed verification attempt
            retry_count: Current retry count
            max_retries: Maximum allowed retries

        Returns:
            True if retry is allowed
        """
        if retry_count >= max_retries:
            return False

        if attempt.is_quality_failure() or attempt.is_liveness_failure():
            return True

        if attempt.is_mismatch():
            return False

        return False
