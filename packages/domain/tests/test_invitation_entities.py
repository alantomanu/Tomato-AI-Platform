"""Tests for invitation domain entities."""

import uuid
from datetime import datetime, timedelta

import pytest

from domain.entities.invitation import (
    Invitation,
    InvitationId,
    InvitationStatus,
    InviteeRole,
)
from domain.value_objects.identifiers import PlatformUserId

TENANT_ID = uuid.UUID("d0000000-0000-4000-8000-000000000001")


class TestInvitation:
    """Test suite for Invitation entity."""

    def test_create_invitation_with_factory(self):
        """Test invitation creation using factory method."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=TENANT_ID,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
            expires_in_days=7,
        )

        assert invitation.id == invitation_id
        assert invitation.email == "user@example.com"
        assert invitation.role == InviteeRole.MEMBER
        assert invitation.invited_by == invited_by
        assert invitation.status == InvitationStatus.PENDING
        assert invitation.expires_at == current_time + timedelta(days=7)

    def test_is_valid_returns_true_for_pending_non_expired(self):
        """Test that valid invitation returns True."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=TENANT_ID,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
            expires_in_days=7,
        )

        assert invitation.is_valid(current_time) is True

    def test_is_valid_returns_false_for_expired(self):
        """Test that expired invitation returns False."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=TENANT_ID,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
            expires_in_days=7,
        )

        # Check validity 8 days later
        future_time = current_time + timedelta(days=8)
        assert invitation.is_valid(future_time) is False

    def test_accept_invitation_marks_as_accepted(self):
        """Test invitation acceptance updates status."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        user_id = PlatformUserId("usr_new123")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=TENANT_ID,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
            expires_in_days=7,
        )

        invitation.accept(user_id, current_time)

        assert invitation.status == InvitationStatus.ACCEPTED
        assert invitation.accepted_by_user_id == user_id
        assert invitation.accepted_at == current_time

    def test_accept_expired_invitation_raises_error(self):
        """Test that accepting expired invitation raises error."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        user_id = PlatformUserId("usr_new123")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=TENANT_ID,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
            expires_in_days=7,
        )

        # Try to accept 8 days later
        future_time = current_time + timedelta(days=8)

        with pytest.raises(ValueError, match="Cannot accept invalid or expired invitation"):
            invitation.accept(user_id, future_time)

    def test_revoke_invitation_marks_as_revoked(self):
        """Test invitation revocation updates status."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        revoked_by = PlatformUserId("usr_admin456")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=TENANT_ID,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
            expires_in_days=7,
        )

        invitation.revoke(revoked_by, current_time, "User no longer needed")

        assert invitation.status == InvitationStatus.REVOKED
        assert invitation.revoked_by == revoked_by
        assert invitation.revoked_at == current_time
        assert invitation.revocation_reason == "User no longer needed"

    def test_revoke_accepted_invitation_raises_error(self):
        """Test that revoking accepted invitation raises error."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        user_id = PlatformUserId("usr_new123")
        revoked_by = PlatformUserId("usr_admin456")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=TENANT_ID,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
            expires_in_days=7,
        )

        # Accept first
        invitation.accept(user_id, current_time)

        # Try to revoke
        with pytest.raises(ValueError, match="Cannot revoke an accepted invitation"):
            invitation.revoke(revoked_by, current_time)

    def test_invitation_requires_valid_email(self):
        """Test that invitation requires valid email."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        current_time = datetime.utcnow()

        with pytest.raises(ValueError, match="valid email"):
            Invitation(
                id=invitation_id,
                tenant_id=TENANT_ID,
                email="invalid-email",
                role=InviteeRole.MEMBER,
                invited_by=invited_by,
                created_at=current_time,
                expires_at=current_time + timedelta(days=7),
            )

    def test_invitation_expires_at_must_be_after_created_at(self):
        """Test that expiration must be after creation."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin123")
        current_time = datetime.utcnow()

        with pytest.raises(ValueError, match="Expiration must be after creation time"):
            Invitation(
                id=invitation_id,
                tenant_id=TENANT_ID,
                email="user@example.com",
                role=InviteeRole.MEMBER,
                invited_by=invited_by,
                created_at=current_time,
                expires_at=current_time - timedelta(days=1),  # Before creation
            )
