"""UTC datetime helpers for timestamptz columns and naive legacy call sites."""

from __future__ import annotations

from datetime import UTC, datetime


def utc_now() -> datetime:
    """Current instant as timezone-aware UTC."""
    return datetime.now(UTC)


def coerce_utc(dt: datetime) -> datetime:
    """Normalize naive or aware datetimes to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)
