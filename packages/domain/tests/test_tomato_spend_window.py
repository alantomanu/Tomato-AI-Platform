"""Spend window parsing for MCP and operator reports."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from domain.tomato.errors import TomatoValidationError
from domain.tomato.spend_window import resolve_spend_window


def test_default_window_is_yesterday_in_india() -> None:
    now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    start, end, local_start, local_end = resolve_spend_window(now=now)
    assert local_start.isoformat() == "2026-12-26"
    assert local_end.isoformat() == "2026-12-26"
    assert start == datetime(2026, 12, 25, 18, 30, tzinfo=UTC)
    assert end == datetime(2026, 12, 26, 18, 30, tzinfo=UTC)


def test_explicit_date_window() -> None:
    start, end, local_start, local_end = resolve_spend_window(day="2026-12-01")
    assert local_start.isoformat() == "2026-12-01"
    assert local_end.isoformat() == "2026-12-01"
    assert start < end


def test_rejects_windows_longer_than_31_days() -> None:
    with pytest.raises(TomatoValidationError):
        resolve_spend_window(start_day="2026-01-01", end_day="2026-03-01")
