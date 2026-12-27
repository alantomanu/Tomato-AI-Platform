"""Allowlisted sort and filter values for operator trace and usage lists."""

from __future__ import annotations

from domain.tomato.errors import TomatoValidationError

TRACE_STATUSES = frozenset({"success", "failed", "partial"})
TRACE_SORTS = frozenset(
    {"newest", "oldest", "latency_desc", "latency_asc", "cost_desc", "tokens_desc"}
)
USAGE_SOURCES = frozenset({"provider_reported", "estimated"})
USAGE_SORTS = frozenset(
    {"newest", "oldest", "tokens_desc", "tokens_asc", "spend_desc", "spend_asc"}
)
SEARCH_MAX_LENGTH = 150
TRACE_LIST_MAX = 100
USAGE_LIST_MAX = 50


def clean_search(value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    if len(trimmed) > SEARCH_MAX_LENGTH:
        raise TomatoValidationError("search is too long", code="invalid_search")
    return trimmed


def require_choice(value: str | None, allowed: frozenset[str], *, field: str) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    if trimmed not in allowed:
        raise TomatoValidationError(f"invalid {field}", code=f"invalid_{field}")
    return trimmed


def require_sort(value: str | None, allowed: frozenset[str], *, default: str) -> str:
    if value is None or not value.strip():
        return default
    trimmed = value.strip()
    if trimmed not in allowed:
        raise TomatoValidationError("invalid sort", code="invalid_sort")
    return trimmed


def clamp_limit(value: int | None, *, default: int, maximum: int) -> int:
    if value is None:
        return default
    if value < 1 or value > maximum:
        raise TomatoValidationError("invalid limit", code="invalid_limit")
    return value
