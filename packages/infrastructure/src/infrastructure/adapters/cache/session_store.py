"""Redis-based session storage implementation."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from redis.asyncio import Redis

from infrastructure.adapters.cache.redis_client import get_redis_client
from infrastructure.database.datetime_compat import coerce_utc, utc_now


class SessionData:
    """Structured session data.

    Attributes:
        session_id: Unique session identifier
        platform_user_id: PlatformUser member UUID
        email: PlatformUser email address
        created_at: Session creation timestamp
        expires_at: Session expiration timestamp
        revoked: Whether session is revoked
        last_activity_at: Last activity timestamp
    """

    def __init__(
        self,
        session_id: str,
        platform_user_id: str,
        email: str,
        created_at: datetime,
        expires_at: datetime,
        revoked: bool = False,
        last_activity_at: datetime | None = None,
    ):
        self.session_id = session_id
        self.platform_user_id = platform_user_id
        self.email = email
        self.created_at = created_at
        self.expires_at = expires_at
        self.revoked = revoked
        self.last_activity_at = last_activity_at or created_at

    def to_dict(self) -> dict[str, Any]:
        """Convert session data to dictionary."""
        return {
            "session_id": self.session_id,
            "platform_user_id": self.platform_user_id,
            "email": self.email,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "revoked": self.revoked,
            "last_activity_at": self.last_activity_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SessionData:
        """Create session data from dictionary."""
        return cls(
            session_id=data["session_id"],
            platform_user_id=data["platform_user_id"],
            email=data["email"],
            created_at=datetime.fromisoformat(data["created_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
            revoked=data.get("revoked", False),
            last_activity_at=datetime.fromisoformat(data["last_activity_at"]),
        )

    @property
    def is_valid(self) -> bool:
        """Check if session is valid (not revoked and not expired)."""
        now = utc_now()
        return not self.revoked and coerce_utc(self.expires_at) > now


class RedisSessionStore:
    """Redis-based session store for authentication sessions.

    Implements caching layer for fast session validation with
    automatic TTL management and token blacklisting.
    """

    def __init__(self, redis_client: Redis | None = None):
        """Initialize session store with Redis client.

        Args:
            redis_client: Optional Redis client (uses global if not provided)
        """
        self.redis = redis_client or get_redis_client()

    async def save_session(
        self,
        session_token: str,
        session_data: SessionData,
    ) -> None:
        """Save session to Redis with automatic TTL.

        Args:
            session_token: Unique session token
            session_data: Session data to store
        """
        key = self._session_key(session_token)
        ttl = int((session_data.expires_at - datetime.utcnow()).total_seconds())

        if ttl > 0:
            await self.redis.setex(
                key,
                ttl,
                json.dumps(session_data.to_dict()),
            )

            # Add to platform_user's active sessions set
            platform_user_key = self._platform_user_sessions_key(session_data.platform_user_id)
            await self.redis.sadd(platform_user_key, session_token)
            await self.redis.expire(platform_user_key, ttl)

    async def get_session(self, session_token: str) -> SessionData | None:
        """Retrieve session from Redis.

        Args:
            session_token: Session token to retrieve

        Returns:
            Session data if found and valid, None otherwise
        """
        key = self._session_key(session_token)
        data = await self.redis.get(key)

        if not data:
            return None

        try:
            session_data = SessionData.from_dict(json.loads(data))
            return session_data if session_data.is_valid else None
        except (json.JSONDecodeError, KeyError, ValueError):
            return None

    async def update_last_activity(self, session_token: str) -> None:
        """Update last activity timestamp for a session.

        Args:
            session_token: Session token to update
        """
        session_data = await self.get_session(session_token)
        if session_data:
            session_data.last_activity_at = datetime.utcnow()
            await self.save_session(session_token, session_data)

    async def revoke_session(self, session_token: str) -> None:
        """Revoke a session by deleting from Redis and adding to blacklist.

        Args:
            session_token: Session token to revoke
        """
        # Get session data to find platform_user_id and expiry
        session_data = await self.get_session(session_token)

        # Delete session from cache
        key = self._session_key(session_token)
        await self.redis.delete(key)

        if session_data:
            # Remove from platform_user's active sessions
            platform_user_key = self._platform_user_sessions_key(session_data.platform_user_id)
            await self.redis.srem(platform_user_key, session_token)

            # Add to revoked tokens blacklist
            ttl = int((session_data.expires_at - datetime.utcnow()).total_seconds())
            if ttl > 0:
                revoked_key = self._revoked_key(session_token)
                await self.redis.setex(revoked_key, ttl, "1")

    async def is_revoked(self, session_token: str) -> bool:
        """Check if a token is in the revoked blacklist.

        Args:
            session_token: Token to check

        Returns:
            True if token is revoked, False otherwise
        """
        revoked_key = self._revoked_key(session_token)
        return await self.redis.exists(revoked_key) > 0

    async def get_platform_user_sessions(self, platform_user_id: str) -> list[str]:
        """Get all active session tokens for a platform_user member.

        Args:
            platform_user_id: PlatformUser UUID

        Returns:
            List of active session tokens
        """
        platform_user_key = self._platform_user_sessions_key(platform_user_id)
        tokens = await self.redis.smembers(platform_user_key)
        return list(tokens) if tokens else []

    async def revoke_all_platform_user_sessions(self, platform_user_id: str) -> None:
        """Revoke all active sessions for a platform_user member.

        Args:
            platform_user_id: PlatformUser UUID
        """
        tokens = await self.get_platform_user_sessions(platform_user_id)
        for token in tokens:
            await self.revoke_session(token)

    async def save_magic_link_token(
        self,
        token: str,
        platform_user_id: str,
        email: str,
        expires_in_seconds: int = 900,  # 15 minutes
    ) -> None:
        """Save magic link token to Redis with TTL.

        Args:
            token: Unique magic link token
            platform_user_id: PlatformUser UUID
            email: PlatformUser email
            expires_in_seconds: Token expiration in seconds (default 15 minutes)
        """
        key = self._magic_link_key(token)
        data = {
            "platform_user_id": platform_user_id,
            "email": email,
            "created_at": datetime.utcnow().isoformat(),
        }
        await self.redis.setex(key, expires_in_seconds, json.dumps(data))

    async def get_magic_link_token(self, token: str) -> dict[str, str] | None:
        """Retrieve magic link token data from Redis.

        Args:
            token: Magic link token

        Returns:
            Token data if found, None otherwise
        """
        key = self._magic_link_key(token)
        data = await self.redis.get(key)

        if not data:
            return None

        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return None

    async def delete_magic_link_token(self, token: str) -> None:
        """Delete magic link token from Redis (mark as used).

        Args:
            token: Magic link token to delete
        """
        key = self._magic_link_key(token)
        await self.redis.delete(key)

    @staticmethod
    def _session_key(token: str) -> str:
        """Generate Redis key for session."""
        return f"session:{token}"

    @staticmethod
    def _platform_user_sessions_key(platform_user_id: str) -> str:
        """Generate Redis key for platform_user's active sessions."""
        return f"platform_user:{platform_user_id}:sessions"

    @staticmethod
    def _revoked_key(token: str) -> str:
        """Generate Redis key for revoked token."""
        return f"revoked:{token}"

    @staticmethod
    def _magic_link_key(token: str) -> str:
        """Generate Redis key for magic link token."""
        return f"magic_link:{token}"
