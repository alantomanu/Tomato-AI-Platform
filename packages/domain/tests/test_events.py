"""Tests for domain events."""

from datetime import UTC, datetime

import pytest

from domain.events import (
    InvitationCreated,
    MagicLinkRequested,
)


class TestAuthEvents:
    def test_magic_link_requested_creation(self) -> None:
        event = MagicLinkRequested.create(
            email="u@example.com",
            magic_link_url="https://example.com/magic?t=abc",
            expires_in_minutes=15,
            user_id="usr-1",
        )
        assert event.event_type == "auth.magic_link_requested"
        assert event.payload["email"] == "u@example.com"
        assert event.payload["expires_in_minutes"] == 15


class TestInvitationEvents:
    def test_invitation_created(self) -> None:
        ts = datetime.now(UTC)
        event = InvitationCreated.create(
            invitation_id="inv-1",
            email="u@example.com",
            role="admin",
            invited_by="admin-1",
            expires_at=ts,
        )
        assert event.event_type == "invitation.created"
        assert event.payload["email"] == "u@example.com"


class TestEventImmutability:
    def test_events_are_immutable(self) -> None:
        event = MagicLinkRequested.create(
            email="u@example.com",
            magic_link_url="https://example.com/m",
            expires_in_minutes=10,
        )
        with pytest.raises(Exception):
            event.event_type = "Modified"  # type: ignore[misc]

    def test_event_ids_are_unique(self) -> None:
        e1 = MagicLinkRequested.create(
            email="a@example.com",
            magic_link_url="https://example.com/a",
            expires_in_minutes=10,
        )
        e2 = MagicLinkRequested.create(
            email="a@example.com",
            magic_link_url="https://example.com/b",
            expires_in_minutes=10,
        )
        assert e1.event_id != e2.event_id
