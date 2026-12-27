"""Tests for email recipient list normalization."""

import pytest

from infrastructure.adapters.email.smtp_provider import (
    ConsoleEmailProviderAdapter,
    format_recipient_list_for_log,
    normalize_recipient_list,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, []),
        ([], []),
        (["a@example.com"], ["a@example.com"]),
        ("ops@example.com", ["ops@example.com"]),
        ("  ", []),
    ],
)
def test_normalize_recipient_list(value: object, expected: list[str]) -> None:
    assert normalize_recipient_list(value) == expected


def test_format_recipient_list_for_log_none() -> None:
    assert format_recipient_list_for_log(None) == "N/A"


@pytest.mark.asyncio
async def test_console_provider_send_accepts_null_cc_bcc() -> None:
    provider = ConsoleEmailProviderAdapter()
    result = await provider.send(
        {
            "to": "user@example.com",
            "subject": "Sign in",
            "from_email": "noreply@example.com",
            "cc": None,
            "bcc": None,
        },
    )
    assert result["success"] is True
