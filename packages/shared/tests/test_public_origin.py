"""Tests for ``shared.http.public_origin``."""

from shared.http.public_origin import (
    normalize_public_browser_origin,
    origin_from_magic_link_page_url,
)


def test_normalize_public_browser_origin_strips_and_lowercases_host() -> None:
    assert normalize_public_browser_origin("HTTPS://Example.COM:8443") == "https://example.com:8443"


def test_normalize_public_browser_origin_rejects_non_http() -> None:
    assert normalize_public_browser_origin("ftp://example.com") is None


def test_origin_from_magic_link_page_url() -> None:
    assert (
        origin_from_magic_link_page_url("http://localhost:3000/auth/verify")
        == "http://localhost:3000"
    )
