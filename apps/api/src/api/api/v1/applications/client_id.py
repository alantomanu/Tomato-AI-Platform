"""Client id generation for tenant-registered applications."""

from __future__ import annotations

import re
import secrets
import unicodedata

_MAX_STORED_CLIENT_ID_LEN = 64


def slugify_name_for_client_id(display_name: str, max_len: int) -> str:
    """ASCII slug from display name for ``fsdp_{slug}_{token}`` client ids."""
    normalized = unicodedata.normalize("NFKD", display_name.strip().lower())
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_only)
    slug = re.sub(r"_+", "_", slug).strip("_")
    if not slug:
        slug = "app"
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("_")
    return slug or "app"


def build_registered_client_id(display_name: str) -> str:
    """
    ``fsdp_{application_name}_{random}`` — name is slugified; random is url-safe.

    Total length is capped at ``_MAX_STORED_CLIENT_ID_LEN`` (DB column).
    """
    token = secrets.token_urlsafe(16)
    prefix = "fsdp_"
    sep = "_"
    max_name = _MAX_STORED_CLIENT_ID_LEN - len(prefix) - len(sep) - len(token)
    name_part = slugify_name_for_client_id(display_name, max(1, max_name))
    return f"{prefix}{name_part}{sep}{token}"
