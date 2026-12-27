"""Date windows for team spend reports."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from domain.tomato.errors import TomatoValidationError

SPEND_TIMEZONE = ZoneInfo("Asia/Kolkata")
_MAX_WINDOW_DAYS = 31


def resolve_spend_window(
    *,
    day: str | None = None,
    start_day: str | None = None,
    end_day: str | None = None,
    now: datetime | None = None,
) -> tuple[datetime, datetime, date, date]:
    """Return a half-open UTC window and the inclusive local dates."""
    current = now.astimezone(SPEND_TIMEZONE) if now is not None else datetime.now(SPEND_TIMEZONE)
    if day and (start_day or end_day):
        raise TomatoValidationError("use date or from/to, not both", code="invalid_spend_window")
    if day:
        local_start = _parse_day(day, current)
        local_end = local_start
    elif start_day or end_day:
        local_start = _parse_day(start_day or end_day or "", current)
        local_end = _parse_day(end_day or start_day or "", current)
    else:
        local_start = current.date() - timedelta(days=1)
        local_end = local_start
    if local_end < local_start:
        raise TomatoValidationError("end date must be on or after start date", code="invalid_spend_window")
    span = (local_end - local_start).days + 1
    if span > _MAX_WINDOW_DAYS:
        raise TomatoValidationError("spend window cannot exceed 31 days", code="invalid_spend_window")
    start = datetime(
        local_start.year, local_start.month, local_start.day, tzinfo=SPEND_TIMEZONE
    ).astimezone(UTC)
    end_exclusive = datetime(
        local_end.year, local_end.month, local_end.day, tzinfo=SPEND_TIMEZONE
    ) + timedelta(days=1)
    return start, end_exclusive.astimezone(UTC), local_start, local_end


def _parse_day(value: str, current: datetime) -> date:
    token = value.strip().casefold()
    if token in {"", "yesterday"}:
        return current.date() - timedelta(days=1)
    if token == "today":
        return current.date()
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise TomatoValidationError(
            "date must be YYYY-MM-DD, today, or yesterday", code="invalid_date"
        ) from exc
