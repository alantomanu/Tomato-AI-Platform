"""Tests for authentication entities."""

from datetime import datetime, timedelta

import pytest

from domain.entities.auth import (
    AuthSession,
    MagicLink,
    MagicLinkToken,
    SessionId,
    SessionStatus,
    UserRole,
)
from domain.value_objects.identifiers import PlatformUserId


def test_magic_link_token_validation():
    """Test magic link token validation."""
    # Valid token
    token = MagicLinkToken(value="a" * 32)
    assert token.value == "a" * 32

    # Empty token should raise error
    with pytest.raises(ValueError, match="cannot be empty"):
        MagicLinkToken(value="")

    # Short token should raise error
    with pytest.raises(ValueError, match="at least 32 characters"):
        MagicLinkToken(value="short")


def test_magic_link_creation():
    """Test magic link entity creation."""
    now = datetime.utcnow()
    expires = now + timedelta(minutes=15)

    magic_link = MagicLink(
        token_hash="hashed_token",
        email="member@example.com",
        created_at=now,
        expires_at=expires,
        used=False,
    )

    assert magic_link.token_hash == "hashed_token"
    assert magic_link.email == "member@example.com"
    assert not magic_link.used


def test_magic_link_validation():
    """Test magic link validation rules."""
    now = datetime.utcnow()
    expires = now + timedelta(minutes=15)

    # Invalid email
    with pytest.raises(ValueError, match="valid email"):
        MagicLink(
            token_hash="hash",
            email="invalid",
            created_at=now,
            expires_at=expires,
        )

    # Expiration before creation
    with pytest.raises(ValueError, match="after creation"):
        MagicLink(
            token_hash="hash",
            email="test@example.com",
            created_at=now,
            expires_at=now - timedelta(minutes=1),
        )


def test_magic_link_is_valid():
    """Test magic link validity check."""
    now = datetime.utcnow()
    expires = now + timedelta(minutes=15)

    magic_link = MagicLink(
        token_hash="hash",
        email="test@example.com",
        created_at=now,
        expires_at=expires,
    )

    # Valid link
    assert magic_link.is_valid(now)

    # Expired link
    assert not magic_link.is_valid(now + timedelta(minutes=20))

    # Used link
    magic_link.mark_as_used(now)
    assert not magic_link.is_valid(now)


def test_magic_link_mark_as_used():
    """Test marking magic link as used."""
    now = datetime.utcnow()
    expires = now + timedelta(minutes=15)

    magic_link = MagicLink(
        token_hash="hash",
        email="test@example.com",
        created_at=now,
        expires_at=expires,
    )

    # Mark as used
    magic_link.mark_as_used(now)
    assert magic_link.used
    assert magic_link.used_at == now

    # Cannot mark as used twice
    with pytest.raises(ValueError, match="already been used"):
        magic_link.mark_as_used(now)


def test_auth_session_creation():
    """Test authentication session creation."""
    now = datetime.utcnow()
    expires = now + timedelta(hours=24)

    session = AuthSession(
        id=SessionId(value="session_123"),
        user_id=PlatformUserId(value="user_123"),
        role=UserRole.MEMBER,
        created_at=now,
        expires_at=expires,
    )

    assert session.id.value == "session_123"
    assert session.role == UserRole.MEMBER
    assert session.status == SessionStatus.ACTIVE


def test_auth_session_validation():
    """Test authentication session validation rules."""
    now = datetime.utcnow()

    # Expiration before creation
    with pytest.raises(ValueError, match="after creation"):
        AuthSession(
            id=SessionId(value="session_123"),
            user_id=PlatformUserId(value="user_123"),
            role=UserRole.MEMBER,
            created_at=now,
            expires_at=now - timedelta(hours=1),
        )


def test_auth_session_is_valid():
    """Test session validity check."""
    now = datetime.utcnow()
    expires = now + timedelta(hours=24)

    session = AuthSession(
        id=SessionId(value="session_123"),
        user_id=PlatformUserId(value="user_123"),
        role=UserRole.MEMBER,
        created_at=now,
        expires_at=expires,
    )

    # Valid session
    assert session.is_valid(now)

    # Expired session
    assert not session.is_valid(now + timedelta(hours=25))

    # Revoked session
    session.revoke(now)
    assert not session.is_valid(now)


def test_auth_session_revoke():
    """Test session revocation."""
    now = datetime.utcnow()
    expires = now + timedelta(hours=24)

    session = AuthSession(
        id=SessionId(value="session_123"),
        user_id=PlatformUserId(value="user_123"),
        role=UserRole.MEMBER,
        created_at=now,
        expires_at=expires,
    )

    # Revoke session
    session.revoke(now)
    assert session.status == SessionStatus.REVOKED
    assert session.revoked_at == now

    # Cannot revoke twice
    with pytest.raises(ValueError, match="already revoked"):
        session.revoke(now)


def test_auth_session_update_activity():
    """Test updating session activity."""
    now = datetime.utcnow()
    expires = now + timedelta(hours=24)

    session = AuthSession(
        id=SessionId(value="session_123"),
        user_id=PlatformUserId(value="user_123"),
        role=UserRole.MEMBER,
        created_at=now,
        expires_at=expires,
    )

    # Update activity
    later = now + timedelta(minutes=30)
    session.update_activity(later)
    assert session.last_activity == later

    # Cannot update activity on expired session
    session.revoke(later)
    with pytest.raises(ValueError, match="invalid session"):
        session.update_activity(later)
