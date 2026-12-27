"""Tests for identity verification business rules."""

from datetime import datetime

import pytest

from domain.entities.facial_identity import (
    FacialIdentityId,
    FacialIdentityProfile,
    VerificationStatus,
)
from domain.rules.identity_verification_rules import IdentityVerificationRules
from domain.value_objects.identifiers import PlatformUserId


class TestIdentityVerificationRules:
    """Test suite for IdentityVerificationRules."""

    def test_validate_enrollment_quality_passes_for_high_quality(self):
        """Test enrollment quality validation for high quality."""
        # Should not raise
        IdentityVerificationRules.validate_enrollment_quality(0.75)
        IdentityVerificationRules.validate_enrollment_quality(0.89)
        IdentityVerificationRules.validate_enrollment_quality(1.0)

    def test_validate_enrollment_quality_raises_for_low_quality(self):
        """Test enrollment quality validation for low quality."""
        with pytest.raises(ValueError, match="below minimum"):
            IdentityVerificationRules.validate_enrollment_quality(0.74)

    def test_validate_verification_scores_all_pass(self):
        """Test verification scores validation when all pass."""
        is_valid, reason = IdentityVerificationRules.validate_verification_scores(
            confidence_score=0.92,
            liveness_score=0.85,
            quality_score=0.88,
        )

        assert is_valid is True
        assert reason == ""

    def test_validate_verification_scores_quality_fails(self):
        """Test verification scores validation when quality fails."""
        is_valid, reason = IdentityVerificationRules.validate_verification_scores(
            confidence_score=0.92,
            liveness_score=0.85,
            quality_score=0.65,  # Too low
        )

        assert is_valid is False
        assert "quality too low" in reason.lower()

    def test_validate_verification_scores_liveness_fails(self):
        """Test verification scores validation when liveness fails."""
        is_valid, reason = IdentityVerificationRules.validate_verification_scores(
            confidence_score=0.92,
            liveness_score=0.75,  # Too low
            quality_score=0.88,
        )

        assert is_valid is False
        assert "liveness" in reason.lower()

    def test_validate_verification_scores_confidence_fails(self):
        """Test verification scores validation when confidence fails."""
        is_valid, reason = IdentityVerificationRules.validate_verification_scores(
            confidence_score=0.80,  # Too low
            liveness_score=0.85,
            quality_score=0.88,
        )

        assert is_valid is False
        assert "confidence" in reason.lower()

    def test_determine_verification_status_success(self):
        """Test status determination for successful verification."""
        status = IdentityVerificationRules.determine_verification_status(
            confidence_score=0.92,
            liveness_score=0.85,
            quality_score=0.88,
            liveness_passed=True,
            anti_spoof_passed=True,
        )

        assert status == VerificationStatus.SUCCESS

    def test_determine_verification_status_quality_failed(self):
        """Test status determination for quality failure."""
        status = IdentityVerificationRules.determine_verification_status(
            confidence_score=0.92,
            liveness_score=0.85,
            quality_score=0.65,  # Too low
            liveness_passed=True,
            anti_spoof_passed=True,
        )

        assert status == VerificationStatus.QUALITY_FAILED

    def test_determine_verification_status_liveness_failed(self):
        """Test status determination for liveness failure."""
        status = IdentityVerificationRules.determine_verification_status(
            confidence_score=0.92,
            liveness_score=0.75,  # Too low
            quality_score=0.88,
            liveness_passed=False,
            anti_spoof_passed=True,
        )

        assert status == VerificationStatus.LIVENESS_FAILED

    def test_determine_verification_status_mismatch(self):
        """Test status determination for identity mismatch."""
        status = IdentityVerificationRules.determine_verification_status(
            confidence_score=0.70,  # Too low
            liveness_score=0.85,
            quality_score=0.88,
            liveness_passed=True,
            anti_spoof_passed=True,
        )

        assert status == VerificationStatus.MISMATCH

    def test_should_suspend_profile_after_threshold(self):
        """Test profile suspension rule."""
        profile_id = FacialIdentityId("fid_test123")
        user_id = PlatformUserId("usr_test123")
        current_time = datetime.utcnow()

        profile = FacialIdentityProfile.create(
            profile_id=profile_id,
            user_id=user_id,
            biometric_storage_key="s3://bucket/key",
            enrollment_quality_score=0.89,
            current_time=current_time,
        )

        # Record failures
        for _ in range(5):
            profile.record_failed_verification()

        assert IdentityVerificationRules.should_suspend_profile(profile) is True

    def test_should_lockout_user_after_threshold(self):
        """Test temporary lockout rule."""
        assert IdentityVerificationRules.should_lockout_user(10) is True
        assert IdentityVerificationRules.should_lockout_user(5) is False

    def test_can_attempt_verification_active_profile(self):
        """Test verification attempt allowed for active profile."""
        profile_id = FacialIdentityId("fid_test123")
        user_id = PlatformUserId("usr_test123")
        current_time = datetime.utcnow()

        profile = FacialIdentityProfile.create(
            profile_id=profile_id,
            user_id=user_id,
            biometric_storage_key="s3://bucket/key",
            enrollment_quality_score=0.89,
            current_time=current_time,
        )

        can_attempt, reason = IdentityVerificationRules.can_attempt_verification(profile)
        assert can_attempt is True
        assert reason == ""

    def test_can_attempt_verification_suspended_profile(self):
        """Test verification attempt blocked for suspended profile."""
        profile_id = FacialIdentityId("fid_test123")
        user_id = PlatformUserId("usr_test123")
        current_time = datetime.utcnow()

        profile = FacialIdentityProfile.create(
            profile_id=profile_id,
            user_id=user_id,
            biometric_storage_key="s3://bucket/key",
            enrollment_quality_score=0.89,
            current_time=current_time,
        )

        profile.suspend(current_time)

        can_attempt, reason = IdentityVerificationRules.can_attempt_verification(profile)
        assert can_attempt is False
        assert "suspended" in reason.lower()
