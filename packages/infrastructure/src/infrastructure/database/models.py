"""SQLAlchemy database models for PlatformUser Readiness Platform.

This module defines all database models following Clean Architecture principles.
Models are part of the infrastructure layer and implement domain interfaces.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from infrastructure.database.datetime_compat import coerce_utc, utc_now


class Base(DeclarativeBase):
    """Base class for all database models."""

    type_annotation_map = {
        uuid.UUID: UUID(as_uuid=True),
        dict: JSONB,
    }


class PlatformRole(Base):
    """Catalog of coarse platform roles (extend with rows as the product grows)."""

    __tablename__ = "platform_roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role_key: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)

    def __repr__(self) -> str:
        return f"<PlatformRole(id={self.id}, role_key={self.role_key!r})>"


class Tenant(Base):
    """Top-level organization (multi-tenant boundary)."""

    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self) -> str:
        return f"<Tenant(id={self.id}, slug={self.slug!r})>"


class ApiApplication(Base):
    """First-party or partner app registered for API access (client credentials + scoped JWTs)."""

    __tablename__ = "api_applications"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    client_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    client_secret_salt: Mapped[str] = mapped_column(String(64), nullable=False)
    client_secret_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    allowed_scopes: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[\"api:read\"]'::jsonb"),
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tenant: Mapped[Tenant] = relationship("Tenant")

    def __repr__(self) -> str:
        return f"<ApiApplication(id={self.id}, client_id={self.client_id!r})>"


class PlatformUser(Base):
    """PlatformUser account (stored in the ``users`` table).

    Domain naming remains *PlatformUser* for the aggregate; the physical table is ``users``.
    """

    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    #: When true, unit MCQ UI may show which options are correct (for demos and walkthroughs only).
    assessment_demo_user: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    tenant: Mapped[Tenant] = relationship("Tenant")

    # Relationships
    auth_sessions: Mapped[list[AuthSession]] = relationship(
        "AuthSession", back_populates="platform_user", cascade="all, delete-orphan"
    )
    magic_link_tokens: Mapped[list[MagicLinkToken]] = relationship(
        "MagicLinkToken", back_populates="platform_user", cascade="all, delete-orphan"
    )
    platform_role_memberships: Mapped[list[UserPlatformRole]] = relationship(
        "UserPlatformRole",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<PlatformUser(id={self.id}, email={self.email}, name={self.name})>"


class UserPlatformRole(Base):
    """Assigns catalog platform roles to a user (many-to-many via junction)."""

    __tablename__ = "user_platform_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    platform_role_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("platform_roles.id", ondelete="CASCADE"),
        primary_key=True,
    )

    user: Mapped[PlatformUser] = relationship("PlatformUser", back_populates="platform_role_memberships")
    platform_role: Mapped[PlatformRole] = relationship("PlatformRole")

    def __repr__(self) -> str:
        return f"<UserPlatformRole(user_id={self.user_id}, platform_role_id={self.platform_role_id})>"


class DbInvitation(Base):
    """Persisted invitation row (invite-only onboarding)."""

    __tablename__ = "invitations"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    #: Display name captured at invite time (applied when the invite is accepted).
    invitee_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    #: Legacy single-role column; kept in sync with ``roles[0]`` for older readers.
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    #: Additive roles assigned at invite time (JSON array of strings).
    roles: Mapped[list[Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[\"member\"]'::jsonb"),
    )
    invited_by: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False, index=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    accepted_by_user_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    revoked_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)


class AuthSession(Base):
    """Authentication session entity.

    Represents an active authentication session with revocation support,
    refresh token rotation, and device/session context binding.
    Sessions are stored in both PostgreSQL (persistent) and Redis (cache).
    """

    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    #: Physical column is ``user_id`` (auth migrations); attribute name stays ``platform_user_id`` for callers.
    platform_user_id: Mapped[uuid.UUID] = mapped_column(
        "user_id",
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    session_token: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    refresh_token_hash: Mapped[str | None] = mapped_column(
        String(255), unique=True, nullable=True, index=True
    )
    session_binding_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    device_context: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    last_rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rotation_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    suspicious_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    # Relationships
    platform_user: Mapped[PlatformUser] = relationship("PlatformUser", back_populates="auth_sessions")

    def __repr__(self) -> str:
        return f"<AuthSession(id={self.id}, platform_user_id={self.platform_user_id}, revoked={self.revoked_at is not None})>"

    @property
    def is_active(self) -> bool:
        """Check if session is active (not revoked, not expired, not suspicious)."""
        now = utc_now()
        return (
            self.revoked_at is None
            and self.suspicious_at is None
            and coerce_utc(self.expires_at) > now
        )


class MagicLinkToken(Base):
    """Magic link authentication token.

    One-time use tokens for passwordless authentication via email.
    Tokens expire after 15 minutes and are marked as used after verification.
    """

    __tablename__ = "magic_link_tokens"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    platform_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)

    # Relationships
    platform_user: Mapped[PlatformUser] = relationship("PlatformUser", back_populates="magic_link_tokens")

    def __repr__(self) -> str:
        return f"<MagicLinkToken(id={self.id}, email={self.email}, used={self.used_at is not None})>"

    @property
    def is_valid(self) -> bool:
        """Check if token is valid (not used and not expired)."""
        now = utc_now()
        return self.used_at is None and coerce_utc(self.expires_at) > now




class EmailTemplate(Base):
    """Email template entity.

    DB-configurable email templates for multi-tenant support.
    Templates support variable substitution and versioning.
    """

    __tablename__ = "email_templates"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    client_id: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True, default="default"
    )
    template_key: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    body_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    variables_schema: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<EmailTemplate(id={self.id}, client_id={self.client_id}, key={self.template_key}, version={self.version})>"


class EmailDeliveryConfig(Base):
    """Email delivery configuration entity.

    DB-configurable email delivery settings per client.
    Includes sender info, BCC/CC recipients, and provider config.
    """

    __tablename__ = "email_delivery_configs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    client_id: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True, index=True
    )
    from_email: Mapped[str] = mapped_column(String(255), nullable=False)
    from_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reply_to: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bcc_list: Mapped[list[str] | None] = mapped_column(
        ARRAY(String), nullable=True
    )
    cc_list: Mapped[list[str] | None] = mapped_column(
        ARRAY(String), nullable=True
    )
    provider_config_ref: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<EmailDeliveryConfig(id={self.id}, client_id={self.client_id}, from={self.from_email})>"


class EmailDeliveryTracking(Base):
    """Email delivery tracking entity for idempotency.

    Tracks email delivery attempts to prevent duplicate sends under:
    - Event replay scenarios
    - Worker restarts
    - Retry attempts
    - Duplicate event delivery
    """

    __tablename__ = "email_delivery_tracking"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    event_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    template_key: Mapped[str] = mapped_column(String(100), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(
        String(50), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="pending"
    )
    provider_message_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    failed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    def __repr__(self) -> str:
        return f"<EmailDeliveryTracking(id={self.id}, event_id={self.event_id}, recipient={self.recipient}, status={self.status})>"


# Register Tomato gateway tables on the shared metadata.
import infrastructure.database.tomato_models as tomato_models  # noqa: E402, F401

