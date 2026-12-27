"""Extract the caller-facing browser origin from an HTTP request (FastAPI / Starlette)."""

from __future__ import annotations

from urllib.parse import urlparse

from fastapi import Request


def pick_client_origin_from_request(request: Request) -> str | None:
    """
    Prefer ``Origin`` (set on credentialed / same-site fetches); otherwise derive from ``Referer``.
    """
    origin = (request.headers.get("origin") or "").strip()
    if origin:
        return origin
    referer = (request.headers.get("referer") or "").strip()
    if not referer:
        return None
    parsed = urlparse(referer)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return None
