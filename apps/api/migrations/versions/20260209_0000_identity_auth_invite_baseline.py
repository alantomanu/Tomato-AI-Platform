"""Baseline schema: multi-tenant identity, API applications, login, invitations, email.

Revision ID: fsdp001_identity_invite_baseline
Revises:
Create Date: 2026-02-09

Single squashed head:

- ``tenants`` — organizations; a default row is inserted for bootstrap users
- ``users`` (per-tenant email uniqueness), ``platform_roles``, ``user_platform_roles``
- ``invitations`` (tenant-scoped)
- ``api_applications`` — registered apps (``client_id`` + secret hash) for API-first access
- ``magic_links``, ``auth_sessions`` — passwordless user login
- Outbox + email template/config + idempotency + delivery tracking for async mail

Registered apps exchange ``client_id`` + ``client_secret`` for scoped JWTs via
``POST /api/v1/auth/oauth/token`` (``grant_type=client_credentials``).
"""

from __future__ import annotations

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "fsdp001_identity_invite_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UUID = postgresql.UUID(as_uuid=True)
_JSONB = postgresql.JSONB(astext_type=sa.Text())

_DEFAULT_TENANT_ID = "d0000000-0000-4000-8000-000000000001"

_TEMPLATE_ID = "a0000000-0000-4000-8000-000000000001"
_CONFIG_ID = "a0000000-0000-4000-8000-000000000002"

_SUBJECT = "Sign in to Full Stack Developer Platform"

_BODY_HTML = """\
<p>Hello {{ email }},</p>
<p>Click the link below to sign in to the admin portal:</p>
<p><a href="{{ magic_link_url }}">Sign in</a></p>
<p>This link expires in {{ expires_in_minutes }} minutes.</p>
<p>If you did not request this email, you can ignore it.</p>
"""

_BODY_TEXT = """\
Hello {{ email }},

Sign in (copy and paste if the link does not open):
{{ magic_link_url }}

This link expires in {{ expires_in_minutes }} minutes.

If you did not request this email, you can ignore it.
"""

_VARIABLES_SCHEMA = {
    "type": "object",
    "required": ["magic_link_url", "expires_in_minutes", "email"],
    "properties": {
        "magic_link_url": {"type": "string"},
        "expires_in_minutes": {"type": "integer"},
        "email": {"type": "string"},
    },
}


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", _UUID, primary_key=True, nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("slug", name="uq_tenants_slug"),
    )
    op.create_index("ix_tenants_status", "tenants", ["status"], unique=False)

    op.execute(
        sa.text(
            """
            INSERT INTO tenants (id, slug, display_name, status)
            SELECT CAST(:id AS uuid), 'default', 'Default organization', 'active'
            WHERE NOT EXISTS (SELECT 1 FROM tenants WHERE slug = 'default')
            """,
        ).bindparams(id=_DEFAULT_TENANT_ID),
    )

    op.create_table(
        "users",
        sa.Column("id", _UUID, primary_key=True, nullable=False),
        sa.Column("tenant_id", _UUID, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "assessment_demo_user",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
    )
    op.create_index("ix_users_tenant_id", "users", ["tenant_id"], unique=False)
    op.create_index("ix_users_status", "users", ["status"], unique=False)

    op.create_table(
        "platform_roles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("role_key", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("role_key", name="uq_platform_roles_role_key"),
    )

    op.create_table(
        "invitations",
        sa.Column("id", sa.String(length=255), nullable=False, primary_key=True),
        sa.Column("tenant_id", _UUID, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("invitee_name", sa.String(length=255), nullable=True),
        sa.Column("roles", _JSONB, nullable=False, server_default=sa.text("'[\"member\"]'::jsonb")),
        sa.Column("invited_by", sa.String(length=255), nullable=False),
        sa.Column("token_hash", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("accepted_at", sa.DateTime(), nullable=True),
        sa.Column("accepted_by_user_id", sa.String(length=255), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_by", sa.String(length=255), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.Column("metadata", _JSONB, nullable=True, server_default=sa.text("'{}'::jsonb")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("token_hash", name="uq_invitations_token_hash"),
    )
    op.create_index("ix_invitations_tenant_id", "invitations", ["tenant_id"], unique=False)
    op.create_index("ix_invitations_email", "invitations", ["email"], unique=False)
    op.create_index("ix_invitations_status", "invitations", ["status"], unique=False)
    op.create_index("ix_invitations_invited_by", "invitations", ["invited_by"], unique=False)
    op.create_index("ix_invitations_expires_at", "invitations", ["expires_at"], unique=False)
    op.create_index("ix_invitations_email_status", "invitations", ["email", "status"], unique=False)

    op.create_table(
        "magic_links",
        sa.Column("token_hash", sa.String(length=255), nullable=False, primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_magic_links_email", "magic_links", ["email"], unique=False)
    op.create_index("ix_magic_links_user_id", "magic_links", ["user_id"], unique=False)
    op.create_index("ix_magic_links_expires_at", "magic_links", ["expires_at"], unique=False)

    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.String(length=255), nullable=False, primary_key=True),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("role", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_activity", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"], unique=False)
    op.create_index("ix_auth_sessions_status", "auth_sessions", ["status"], unique=False)
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"], unique=False)

    op.create_table(
        "user_platform_roles",
        sa.Column("user_id", _UUID, nullable=False),
        sa.Column("platform_role_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["platform_role_id"], ["platform_roles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "platform_role_id"),
    )
    op.create_index(
        "ix_user_platform_roles_user_id",
        "user_platform_roles",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "api_applications",
        sa.Column("id", _UUID, primary_key=True, nullable=False),
        sa.Column("tenant_id", _UUID, nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("client_id", sa.String(length=64), nullable=False),
        sa.Column("client_secret_salt", sa.String(length=64), nullable=False),
        sa.Column("client_secret_hash", sa.String(length=128), nullable=False),
        sa.Column(
            "allowed_scopes",
            _JSONB,
            nullable=False,
            server_default=sa.text("'[\"api:read\"]'::jsonb"),
        ),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("client_id", name="uq_api_applications_client_id"),
    )
    op.create_index("ix_api_applications_tenant_id", "api_applications", ["tenant_id"], unique=False)
    op.create_index("ix_api_applications_status", "api_applications", ["status"], unique=False)

    op.create_table(
        "email_templates",
        sa.Column("id", _UUID, primary_key=True, nullable=False),
        sa.Column("client_id", sa.String(length=100), nullable=False),
        sa.Column("template_key", sa.String(length=100), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("body_html", sa.Text(), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=True),
        sa.Column("variables_schema", _JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_email_templates_client_id", "email_templates", ["client_id"], unique=False)
    op.create_index("ix_email_templates_template_key", "email_templates", ["template_key"], unique=False)
    op.create_index(
        "ix_email_templates_client_key_active",
        "email_templates",
        ["client_id", "template_key", "is_active"],
        unique=False,
    )

    op.create_table(
        "email_delivery_configs",
        sa.Column("id", _UUID, primary_key=True, nullable=False),
        sa.Column("client_id", sa.String(length=100), nullable=False),
        sa.Column("from_email", sa.String(length=255), nullable=False),
        sa.Column("from_name", sa.String(length=255), nullable=True),
        sa.Column("reply_to", sa.String(length=255), nullable=True),
        sa.Column("bcc_list", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("cc_list", postgresql.ARRAY(sa.String()), nullable=True),
        sa.Column("provider_config_ref", sa.String(length=100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("client_id", name="uq_email_delivery_configs_client_id"),
    )

    op.create_table(
        "event_outbox",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=50), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("aggregate_type", sa.String(length=100), nullable=True),
        sa.Column("aggregate_id", sa.String(length=50), nullable=False),
        sa.Column("payload", _JSONB, nullable=False),
        sa.Column("metadata", _JSONB, nullable=False),
        sa.Column("correlation_id", sa.String(length=50), nullable=True),
        sa.Column("causation_id", sa.String(length=50), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("next_retry_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("dispatched_at", sa.DateTime(), nullable=True),
        sa.Column("failed_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("failed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", name="uq_event_outbox_event_id"),
    )
    op.create_index("ix_event_outbox_event_id", "event_outbox", ["event_id"], unique=False)
    op.create_index("ix_event_outbox_event_type", "event_outbox", ["event_type"], unique=False)
    op.create_index("ix_event_outbox_aggregate_type", "event_outbox", ["aggregate_type"], unique=False)
    op.create_index("ix_event_outbox_correlation_id", "event_outbox", ["correlation_id"], unique=False)
    op.create_index("ix_event_outbox_status", "event_outbox", ["status"], unique=False)
    op.create_index("ix_event_outbox_next_retry_at", "event_outbox", ["next_retry_at"], unique=False)
    op.create_index("ix_event_outbox_published", "event_outbox", ["published"], unique=False)
    op.create_index("ix_event_outbox_created_at", "event_outbox", ["created_at"], unique=False)
    op.create_index(
        "ix_event_outbox_dispatcher_query",
        "event_outbox",
        ["status", "next_retry_at", "created_at"],
        unique=False,
        postgresql_where=sa.text("status = 'pending'"),
    )

    op.create_table(
        "idempotency_tracking",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=50), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("consumer_name", sa.String(length=100), nullable=False),
        sa.Column("correlation_id", sa.String(length=50), nullable=True),
        sa.Column("first_processed_at", sa.DateTime(), nullable=False),
        sa.Column("last_processed_at", sa.DateTime(), nullable=False),
        sa.Column(
            "processing_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="success"),
        sa.Column("result_hash", sa.String(length=64), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_idempotency_tracking_event_id", "idempotency_tracking", ["event_id"], unique=False)
    op.create_index("ix_idempotency_tracking_event_type", "idempotency_tracking", ["event_type"], unique=False)
    op.create_index(
        "ix_idempotency_tracking_consumer_name",
        "idempotency_tracking",
        ["consumer_name"],
        unique=False,
    )
    op.create_index(
        "ix_idempotency_tracking_correlation_id",
        "idempotency_tracking",
        ["correlation_id"],
        unique=False,
    )
    op.create_index(
        "ix_idempotency_tracking_event_consumer",
        "idempotency_tracking",
        ["event_id", "consumer_name"],
        unique=True,
    )

    op.create_table(
        "email_delivery_tracking",
        sa.Column("id", _UUID, primary_key=True, nullable=False),
        sa.Column("event_id", sa.String(length=50), nullable=False),
        sa.Column("recipient", sa.String(length=255), nullable=False),
        sa.Column("template_key", sa.String(length=100), nullable=False),
        sa.Column("correlation_id", sa.String(length=50), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column(
            "attempt_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_email_delivery_tracking_event_id", "email_delivery_tracking", ["event_id"], unique=False)
    op.create_index(
        "ix_email_delivery_tracking_correlation_id",
        "email_delivery_tracking",
        ["correlation_id"],
        unique=False,
    )
    op.create_index("ix_email_delivery_tracking_status", "email_delivery_tracking", ["status"], unique=False)
    op.create_index(
        "ix_email_delivery_tracking_created_at",
        "email_delivery_tracking",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_email_delivery_tracking_event_recipient",
        "email_delivery_tracking",
        ["event_id", "recipient"],
        unique=False,
    )

    op.execute(
        sa.text(
            "INSERT INTO platform_roles (role_key) VALUES "
            "('member'), ('admin'), ('super_admin') "
            "ON CONFLICT (role_key) DO NOTHING",
        ),
    )

    conn = op.get_bind()
    template_exists = conn.execute(
        sa.text(
            "SELECT 1 FROM email_templates "
            "WHERE client_id = :cid AND template_key = :tk LIMIT 1",
        ),
        {"cid": "default", "tk": "auth.magic_link"},
    ).scalar()
    if not template_exists:
        conn.execute(
            sa.text(
                """
                INSERT INTO email_templates (
                    id, client_id, template_key, subject, body_html, body_text,
                    variables_schema, is_active, version
                ) VALUES (
                    CAST(:id AS uuid), :client_id, :template_key, :subject, :body_html, :body_text,
                    CAST(:variables_schema AS jsonb), true, 1
                )
                """,
            ),
            {
                "id": _TEMPLATE_ID,
                "client_id": "default",
                "template_key": "auth.magic_link",
                "subject": _SUBJECT,
                "body_html": _BODY_HTML,
                "body_text": _BODY_TEXT,
                "variables_schema": json.dumps(_VARIABLES_SCHEMA),
            },
        )

    conn.execute(
        sa.text(
            """
            INSERT INTO email_delivery_configs (
                id, client_id, from_email, from_name, reply_to,
                bcc_list, cc_list, provider_config_ref, is_active
            ) VALUES (
                CAST(:id AS uuid), :client_id, :from_email, :from_name, :reply_to,
                NULL, NULL, NULL, true
            )
            ON CONFLICT (client_id) DO NOTHING
            """,
        ),
        {
            "id": _CONFIG_ID,
            "client_id": "default",
            "from_email": "noreply@platform.example.com",
            "from_name": "Full Stack Developer Platform",
            "reply_to": "support@platform.example.com",
        },
    )


def downgrade() -> None:
    op.drop_index("ix_email_delivery_tracking_event_recipient", table_name="email_delivery_tracking")
    op.drop_index("ix_email_delivery_tracking_created_at", table_name="email_delivery_tracking")
    op.drop_index("ix_email_delivery_tracking_status", table_name="email_delivery_tracking")
    op.drop_index("ix_email_delivery_tracking_correlation_id", table_name="email_delivery_tracking")
    op.drop_index("ix_email_delivery_tracking_event_id", table_name="email_delivery_tracking")
    op.drop_table("email_delivery_tracking")

    op.drop_index("ix_idempotency_tracking_event_consumer", table_name="idempotency_tracking")
    op.drop_index("ix_idempotency_tracking_correlation_id", table_name="idempotency_tracking")
    op.drop_index("ix_idempotency_tracking_consumer_name", table_name="idempotency_tracking")
    op.drop_index("ix_idempotency_tracking_event_type", table_name="idempotency_tracking")
    op.drop_index("ix_idempotency_tracking_event_id", table_name="idempotency_tracking")
    op.drop_table("idempotency_tracking")

    op.drop_index("ix_event_outbox_dispatcher_query", table_name="event_outbox")
    op.drop_index("ix_event_outbox_created_at", table_name="event_outbox")
    op.drop_index("ix_event_outbox_published", table_name="event_outbox")
    op.drop_index("ix_event_outbox_next_retry_at", table_name="event_outbox")
    op.drop_index("ix_event_outbox_status", table_name="event_outbox")
    op.drop_index("ix_event_outbox_correlation_id", table_name="event_outbox")
    op.drop_index("ix_event_outbox_aggregate_type", table_name="event_outbox")
    op.drop_index("ix_event_outbox_event_type", table_name="event_outbox")
    op.drop_index("ix_event_outbox_event_id", table_name="event_outbox")
    op.drop_table("event_outbox")

    op.drop_table("email_delivery_configs")

    op.drop_index("ix_email_templates_client_key_active", table_name="email_templates")
    op.drop_index("ix_email_templates_template_key", table_name="email_templates")
    op.drop_index("ix_email_templates_client_id", table_name="email_templates")
    op.drop_table("email_templates")

    op.drop_index("ix_api_applications_status", table_name="api_applications")
    op.drop_index("ix_api_applications_tenant_id", table_name="api_applications")
    op.drop_table("api_applications")

    op.drop_index("ix_user_platform_roles_user_id", table_name="user_platform_roles")
    op.drop_table("user_platform_roles")

    op.drop_index("ix_auth_sessions_expires_at", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_status", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_user_id", table_name="auth_sessions")
    op.drop_table("auth_sessions")

    op.drop_index("ix_magic_links_expires_at", table_name="magic_links")
    op.drop_index("ix_magic_links_user_id", table_name="magic_links")
    op.drop_index("ix_magic_links_email", table_name="magic_links")
    op.drop_table("magic_links")

    op.drop_index("ix_invitations_email_status", table_name="invitations")
    op.drop_index("ix_invitations_expires_at", table_name="invitations")
    op.drop_index("ix_invitations_invited_by", table_name="invitations")
    op.drop_index("ix_invitations_status", table_name="invitations")
    op.drop_index("ix_invitations_email", table_name="invitations")
    op.drop_index("ix_invitations_tenant_id", table_name="invitations")
    op.drop_table("invitations")

    op.drop_table("platform_roles")

    op.drop_index("ix_users_status", table_name="users")
    op.drop_index("ix_users_tenant_id", table_name="users")
    op.drop_table("users")

    op.drop_index("ix_tenants_status", table_name="tenants")
    op.drop_table("tenants")
