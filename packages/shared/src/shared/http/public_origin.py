"""Normalize browser origins for cross-request comparison (magic link binding)."""

from __future__ import annotations

from urllib.parse import urlparse


def normalize_public_browser_origin(raw: str | None) -> str | None:
    """
    Normalize an ``Origin`` header (or equivalent) to ``scheme://host[:port]`` lowercase.

    Returns ``None`` if the value is missing or not a usable http(s) origin.
    """
    if raw is None:
        return None
    text = raw.strip().rstrip("/")
    if not text:
        return None
    if "://" not in text:
        return None
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https"):
        return None
    netloc = (parsed.netloc or "").strip().lower()
    if not netloc:
        return None
    return f"{parsed.scheme.lower()}://{netloc}"


def origin_from_magic_link_page_url(page_url: str | None) -> str | None:
    """
    Derive a browser origin from the configured magic-link verify page URL.

    ``magic_link_base_url`` is typically ``https://app.example.com/auth/verify``; this returns
    ``https://app.example.com``.
    """
    return normalize_public_browser_origin(page_url)
