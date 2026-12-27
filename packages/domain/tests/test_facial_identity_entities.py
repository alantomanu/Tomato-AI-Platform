"""Tests for facial identity domain entities."""

from datetime import datetime

import pytest

from domain.entities.facial_identity import (
    FacialIdentityId,
    FacialIdentityProfile,
    FacialIdentityStatus,
    IdentityVerificationAttempt,
    VerificationAttemptId,
    VerificationStatus,
)
from domain.value_objects.identifiers import PlatformUserId


class TestFacialIdentityProfile:
    """Test suite for FacialIdentityProfile entity."""

    def test_create_profile_with_factory(self):
        """Test profile creation using factory method."""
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

        assert profile.id == profile_id
        assert profile.user_id == user_id
        assert profile.status == FacialIdentityStatus.ACTIVE
        assert profile.enrollment_quality_score == 0.89
        assert profile.verification_count == 0
        assert profile.failed_verification_count == 0

    def test_is_active_returns_true_for_active_profile(self):
        """Test that active profile returns True."""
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

        assert profile.is_active() is True

    def test_suspend_profile_changes_status(self):
        """Test profile suspension updates status."""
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

        assert profile.status == FacialIdentityStatus.SUSPENDED
        assert profile.suspended_at == current_time
        assert profile.is_active() is False

    def test_reactivate_suspended_profile(self):
        """Test reactivating a suspended profile."""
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
        profile.reactivate()

        assert profile.status == FacialIdentityStatus.ACTIVE
        assert profile.suspended_at is None
        assert profile.is_active() is True

    def test_revoke_profile_is_permanent(self):
        """Test that revocation is permanent."""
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

        profile.revoke(current_time)

        assert profile.status == FacialIdentityStatus.REVOKED
        assert profile.revoked_at == current_time
        assert profile.is_active() is False

        # Cannot reactivate revoked profile
        with pytest.raises(ValueError):
            profile.reactivate()

    def test_record_successful_verification_increments_count(self):
        """Test successful verification tracking."""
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

        profile.record_successful_verification(current_time)

        assert profile.verification_count == 1
        assert profile.last_verified_at == current_time

    def test_record_failed_verification_increments_count(self):
        """Test failed verification tracking."""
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

        profile.record_failed_verification()

        assert profile.failed_verification_count == 1

    def test_should_suspend_after_threshold_failures(self):
        """Test that profile should be suspended after threshold failures."""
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

        # Record 5 failures
        for _ in range(5):
            profile.record_failed_verification()

        assert profile.should_suspend_due_to_failures(threshold=5) is True


class TestIdentityVerificationAttempt:
    """Test suite for IdentityVerificationAttempt entity."""

    def test_create_successful_attempt(self):
        """Test creating successful verification attempt."""
        attempt_id = VerificationAttemptId("vrf_test123")
        user_id = PlatformUserId("usr_test123")
        facial_identity_id = FacialIdentityId("fid_test123")
        current_time = datetime.utcnow()

        attempt = IdentityVerificationAttempt.create_successful(
            attempt_id=attempt_id,
            user_id=user_id,
            facial_identity_id=facial_identity_id,
            confidence_score=0.92,
            liveness_score=0.85,
            quality_score=0.88,
            current_time=current_time,
        )

        assert attempt.status == VerificationStatus.SUCCESS
        assert attempt.confidence_score == 0.92
        assert attempt.liveness_passed is True
        assert attempt.anti_spoof_passed is True
        assert attempt.is_successful() is True

    def test_create_failed_attempt(self):
        """Test creating failed verification attempt."""
        attempt_id = VerificationAttemptId("vrf_test123")
        user_id = PlatformUserId("usr_test123")
        facial_identity_id = FacialIdentityId("fid_test123")
        current_time = datetime.utcnow()

        attempt = IdentityVerificationAttempt.create_failed(
            attempt_id=attempt_id,
            user_id=user_id,
            facial_identity_id=facial_identity_id,
            status=VerificationStatus.LIVENESS_FAILED,
            failure_reason="Liveness detection failed",
            current_time=current_time,
            liveness_score=0.65,
        )

        assert attempt.status == VerificationStatus.LIVENESS_FAILED
        assert attempt.liveness_passed is False
        assert attempt.anti_spoof_passed is False
        assert attempt.is_successful() is False
        assert attempt.is_liveness_failure() is True

    def test_successful_verification_requires_liveness_passed(self):
        """Test that successful verification must have liveness passed."""
        attempt_id = VerificationAttemptId("vrf_test123")
        user_id = PlatformUserId("usr_test123")
        facial_identity_id = FacialIdentityId("fid_test123")
        current_time = datetime.utcnow()

        with pytest.raises(ValueError, match="must have passed liveness"):
            IdentityVerificationAttempt(
                id=attempt_id,
                user_id=user_id,
                facial_identity_id=facial_identity_id,
                attempted_at=current_time,
                status=VerificationStatus.SUCCESS,
                confidence_score=0.92,
                liveness_passed=False,  # Contradiction
                liveness_score=0.85,
                quality_score=0.88,
                anti_spoof_passed=True,
            )

    def test_verification_scores_must_be_between_0_and_1(self):
        """Test that verification scores must be in valid range."""
        attempt_id = VerificationAttemptId("vrf_test123")
        user_id = PlatformUserId("usr_test123")
        facial_identity_id = FacialIdentityId("fid_test123")
        current_time = datetime.utcnow()

        with pytest.raises(ValueError, match="between 0.0 and 1.0"):
            IdentityVerificationAttempt.create_successful(
                attempt_id=attempt_id,
                user_id=user_id,
                facial_identity_id=facial_identity_id,
                confidence_score=1.5,  # Invalid
                liveness_score=0.85,
                quality_score=0.88,
                current_time=current_time,
            )
