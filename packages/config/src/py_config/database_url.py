"""Normalize hosted PostgreSQL URLs for the async SQLAlchemy engine."""

from __future__ import annotations

import ssl
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_ASYNCPG_PREFIX = "postgresql+asyncpg://"
_SYNC_PREFIXES = (
    "postgres://",
    "postgresql://",
    "postgresql+psycopg://",
    "postgresql+psycopg2://",
)
_LIBPQ_SSL_KEYS = frozenset({"sslmode", "ssl"})


def to_asyncpg_database_url(database_url: str) -> str:
    """
    Convert a managed-host Postgres URL into the asyncpg driver URL.

    Render and similar hosts emit ``postgresql://`` or ``postgres://``. SQLAlchemy
    treats those as the default sync dialect and then imports ``psycopg2``.
    Libpq ``sslmode`` query params are stripped because asyncpg uses connect_args.
    """
    raw = (database_url or "").strip()
    if not raw:
        raise ValueError("database_url is required")

    rewritten = raw
    if not raw.startswith(_ASYNCPG_PREFIX):
        rewritten = ""
        for prefix in _SYNC_PREFIXES:
            if raw.startswith(prefix):
                rewritten = _ASYNCPG_PREFIX + raw[len(prefix) :]
                break
        if not rewritten:
            raise ValueError(
                "database_url must start with postgresql://, postgres://, or postgresql+asyncpg://"
            )

    parts = urlsplit(rewritten)
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in _LIBPQ_SSL_KEYS
    ]
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
    )


def asyncpg_ssl_context() -> ssl.SSLContext:
    """Encrypt Postgres traffic without verifying hosted self-signed certificates."""
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context
