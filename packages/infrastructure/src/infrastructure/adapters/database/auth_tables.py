"""SQLAlchemy Core table definitions for clean-architecture auth tables."""

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Integer, MetaData, String, Table, Text
from sqlalchemy.dialects.postgresql import JSONB

_auth_meta = MetaData()

magic_links_table = Table(
    "magic_links",
    _auth_meta,
    Column("token_hash", String(255), primary_key=True),
    Column("email", String(255), nullable=False),
    Column("user_id", String(36)),
    Column("created_at", DateTime, nullable=False),
    Column("expires_at", DateTime, nullable=False),
    Column("used", Boolean, nullable=False),
    Column("used_at", DateTime),
    Column("request_origin", String(512)),
    Column("request_device_fingerprint", JSONB),
)

auth_sessions_table = Table(
    "auth_sessions",
    _auth_meta,
    Column("id", String(255), primary_key=True),
    Column("user_id", String(36), nullable=False),
    Column("role", String(50), nullable=False),
    Column("status", String(50), nullable=False),
    Column("created_at", DateTime, nullable=False),
    Column("expires_at", DateTime, nullable=False),
    Column("revoked_at", DateTime),
    Column("last_activity", DateTime),
)

event_outbox_table = Table(
    "event_outbox",
    _auth_meta,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("event_id", String(50), nullable=False),
    Column("event_type", String(100), nullable=False),
    Column("aggregate_type", String(100)),
    Column("aggregate_id", String(50), nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("metadata", JSONB, nullable=False),
    Column("correlation_id", String(50)),
    Column("causation_id", String(50)),
    Column("status", String(20), nullable=False),
    Column("retry_count", Integer, nullable=False),
    Column("next_retry_at", DateTime),
    Column("created_at", DateTime, nullable=False),
    Column("dispatched_at", DateTime),
    Column("failed_at", DateTime),
    Column("last_error", Text),
    Column("published", Boolean, nullable=False),
    Column("published_at", DateTime),
    Column("failed", Boolean, nullable=False),
)
