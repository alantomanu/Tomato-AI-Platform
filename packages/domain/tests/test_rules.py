"""Tests for domain rules."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from domain.entities.invitation import Invitation, InvitationId, InvitationStatus, InviteeRole
from domain.rules import InvitationRules
from domain.value_objects import PlatformUserId


def _sample_invitation(**overrides: object) -> Invitation:
    now = datetime.now(UTC)
    tid = uuid.uuid4()
    data: dict[str, object] = {
        "id": InvitationId("inv-1"),
        "tenant_id": tid,
        "email": "new@example.com",
        "role": InviteeRole.MEMBER,
        "invited_by": PlatformUserId("admin-1"),
        "created_at": now,
        "expires_at": now + timedelta(days=7),
        "status": InvitationStatus.PENDING,
    }
    data.update(overrides)
    return Invitation(**data)  # type: ignore[arg-type]


class TestInvitationRules:
    def test_validate_expiration_period_bounds(self) -> None:
        InvitationRules.validate_expiration_period(1)
        InvitationRules.validate_expiration_period(30)
        with pytest.raises(ValueError, match="at least"):
            InvitationRules.validate_expiration_period(0)
        with pytest.raises(ValueError, match="more than"):
            InvitationRules.validate_expiration_period(31)

    def test_can_user_invite_admin_only(self) -> None:
        uid = PlatformUserId("u1")
        assert InvitationRules.can_user_invite(uid, "admin")
        assert not InvitationRules.can_user_invite(uid, "member")

    def test_can_revoke_invitation(self) -> None:
        inv = _sample_invitation(invited_by=PlatformUserId("creator-1"))
        assert InvitationRules.can_revoke_invitation(inv, PlatformUserId("other"), "admin")
        assert InvitationRules.can_revoke_invitation(inv, PlatformUserId("creator-1"), "member")
        assert not InvitationRules.can_revoke_invitation(inv, PlatformUserId("other"), "member")
