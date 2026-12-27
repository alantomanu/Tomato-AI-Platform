"""Tests for invitation business rules."""

import uuid
from datetime import datetime, timedelta

import pytest

from domain.entities.invitation import Invitation, InvitationId, InviteeRole
from domain.rules.invitation_rules import InvitationRules
from domain.value_objects.identifiers import PlatformUserId

TENANT_ID = uuid.UUID("d0000000-0000-4000-8000-000000000001")


class TestInvitationRules:
    """Test suite for InvitationRules."""

    def test_validate_expiration_period_valid(self):
        """Test that valid expiration periods pass validation."""
        # Should not raise
        InvitationRules.validate_expiration_period(1)
        InvitationRules.validate_expiration_period(7)
        InvitationRules.validate_expiration_period(30)

    def test_validate_expiration_period_too_short(self):
        """Test that too short expiration raises error."""
        with pytest.raises(ValueError, match="at least 1 day"):
            InvitationRules.validate_expiration_period(0)

    def test_validate_expiration_period_too_long(self):
        """Test that too long expiration raises error."""
        with pytest.raises(ValueError, match="more than 30 days"):
            InvitationRules.validate_expiration_period(31)

    def test_can_user_invite_admin_returns_true(self):
        """Test that admins can invite."""
        user_id = PlatformUserId("usr_admin123")
        assert InvitationRules.can_user_invite(user_id, "admin") is True

    def test_can_user_invite_member_returns_false(self):
        """Test that platform_user cannot invite."""
        user_id = PlatformUserId("usr_member123")
        assert InvitationRules.can_user_invite(user_id, "member") is False

    def test_can_revoke_invitation_admin_can_revoke(self):
        """Test that admins can revoke any invitation."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin1")
        revoking_user = PlatformUserId("usr_admin2")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=TENANT_ID,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
        )

        assert InvitationRules.can_revoke_invitation(
            invitation, revoking_user, "admin"
        ) is True

    def test_can_revoke_invitation_creator_can_revoke(self):
        """Test that invitation creator can revoke their invitation."""
        invitation_id = InvitationId("inv_test123")
        invited_by = PlatformUserId("usr_admin1")
        current_time = datetime.utcnow()

        invitation = Invitation.create(
            invitation_id=invitation_id,
            tenant_id=TENANT_ID,
            email="user@example.com",
            role=InviteeRole.MEMBER,
            invited_by=invited_by,
            token_hash="abc123hash",
            current_time=current_time,
        )

        assert InvitationRules.can_revoke_invitation(
            invitation, invited_by, "member"
        ) is True

    def test_validate_email_uniqueness_passes_for_new_email(self):
        """Test email uniqueness validation for new email."""
        existing_emails = ["user1@example.com", "user2@example.com"]

        # Should not raise
        InvitationRules.validate_email_uniqueness("new@example.com", existing_emails)

    def test_validate_email_uniqueness_raises_for_existing(self):
        """Test email uniqueness validation for existing email."""
        existing_emails = ["user1@example.com", "user2@example.com"]

        with pytest.raises(ValueError, match="already has a pending invitation"):
            InvitationRules.validate_email_uniqueness("user1@example.com", existing_emails)

    def test_should_expire_invitation_returns_true(self):
        """Test expiration check for past date."""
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

        future_time = current_time + timedelta(days=8)
        assert InvitationRules.should_expire_invitation(invitation, future_time) is True
