"""Tomato PII, blocked-topic, and JSON-schema domain checks."""

from __future__ import annotations

import pytest

from domain.tomato.errors import TomatoValidationError
from domain.tomato.guardrails import (
    contains_blocked_topic,
    extract_json_schema,
    interpolate_prompt,
    parse_json_output,
    redact_pii,
    validate_json_schema,
)


def test_redact_pii_covers_required_patterns() -> None:
    text = (
        "Call 9876543210 or email ada@tomato.test. "
        "Aadhaar 1234 5678 9012 PAN ABCDE1234F"
    )
    redacted = redact_pii(text)
    assert "9876543210" not in redacted
    assert "ada@tomato.test" not in redacted
    assert "1234 5678 9012" not in redacted
    assert "ABCDE1234F" not in redacted
    assert "[REDACTED_PHONE]" in redacted
    assert "[REDACTED_EMAIL]" in redacted
    assert "[REDACTED_AADHAAR]" in redacted
    assert "[REDACTED_PAN]" in redacted


def test_redact_pii_covers_hindi_and_devanagari_digits() -> None:
    text = (
        "मेरा मोबाइल नंबर ९९८८७७६६५५ है, ईमेल ada@tomato.test, "
        "आधार १२३४ ५६७८ ९०१२, पैन ABCDE1234F. ऑर्डर १००१"
    )
    redacted = redact_pii(text)
    assert "९९८८७७६६५५" not in redacted
    assert "9988776655" not in redacted
    assert "ada@tomato.test" not in redacted
    assert "१२३४ ५६७८ ९०१२" not in redacted
    assert "ABCDE1234F" not in redacted
    assert "[REDACTED_PHONE]" in redacted
    assert "[REDACTED_EMAIL]" in redacted
    assert "[REDACTED_AADHAAR]" in redacted
    assert "[REDACTED_PAN]" in redacted
    assert "ऑर्डर १००१" in redacted


def test_blocked_topic_is_case_insensitive() -> None:
    assert contains_blocked_topic("Talk about Weapons please", ["weapons"]) == "weapons"
    assert contains_blocked_topic("refund the order", ["weapons"]) is None


def test_json_schema_validation_and_repair_inputs() -> None:
    schema = extract_json_schema(
        {
            "type": "json_schema",
            "json_schema": {
                "schema": {
                    "type": "object",
                    "required": ["status"],
                    "properties": {"status": {"type": "string"}},
                }
            },
        }
    )
    assert schema is not None
    parsed = parse_json_output('{"status":"ok"}')
    validate_json_schema(parsed, schema)
    with pytest.raises(TomatoValidationError):
        validate_json_schema({"status": 1}, schema)


def test_interpolate_prompt_variables() -> None:
    assert interpolate_prompt("Refund {{order_id}}", {"order_id": "ord_1001"}) == "Refund ord_1001"
