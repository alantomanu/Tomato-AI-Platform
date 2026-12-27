"""Collect User-Agent Client Hints from inbound requests for device binding."""

from __future__ import annotations

from fastapi import Request

_CLIENT_HINT_HEADER_NAMES: tuple[str, ...] = (
    "sec-ch-ua",
    "sec-ch-ua-mobile",
    "sec-ch-ua-platform",
    "sec-ch-ua-arch",
    "sec-ch-ua-model",
)


def collect_client_hint_headers(request: Request) -> dict[str, str]:
    """Return lower-cased header names with values for client-hint forwarding."""
    out: dict[str, str] = {}
    for name in _CLIENT_HINT_HEADER_NAMES:
        value = request.headers.get(name)
        if value and value.strip():
            out[name] = value.strip()
    return out
