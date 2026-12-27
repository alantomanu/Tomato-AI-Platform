"""PII redaction, blocked-topic checks, and JSON schema validation."""

from __future__ import annotations

import json
import re
from typing import Any

from domain.tomato.errors import TomatoValidationError

_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
_PHONE = re.compile(
    r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)|(?<!\d)\+?\d{1,3}[\s-]?\(?\d{3}\)?[\s-]?\d{3}[\s-]?\d{4}(?!\d)"
)
_AADHAAR = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")
_PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE)
_DEVANAGARI_TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")

_REDACTED = {
    "email": "[REDACTED_EMAIL]",
    "phone": "[REDACTED_PHONE]",
    "aadhaar": "[REDACTED_AADHAAR]",
    "pan": "[REDACTED_PAN]",
}


def _fold_indic_digits(text: str) -> str:
    """Map Devanagari digits to ASCII so Hindi PII matches the same patterns."""
    return text.translate(_DEVANAGARI_TO_ASCII)


def _replace_folded(text: str, pattern: re.Pattern[str], replacement: str) -> str:
    """Redact matches found after digit folding, keeping non-PII Hindi digits intact."""
    folded = _fold_indic_digits(text)
    if folded == text:
        return pattern.sub(replacement, text)
    pieces: list[str] = []
    last = 0
    for match in pattern.finditer(folded):
        pieces.append(text[last : match.start()])
        pieces.append(replacement)
        last = match.end()
    pieces.append(text[last:])
    return "".join(pieces)


def redact_pii(
    text: str,
    *,
    phone: bool = True,
    email: bool = True,
    aadhaar: bool = True,
    pan: bool = True,
) -> str:
    """Replace configured PII patterns with stable placeholders."""
    redacted = text
    if email:
        redacted = _replace_folded(redacted, _EMAIL, _REDACTED["email"])
    if aadhaar:
        redacted = _replace_folded(redacted, _AADHAAR, _REDACTED["aadhaar"])
    if pan:
        redacted = _replace_folded(redacted, _PAN, _REDACTED["pan"])
    if phone:
        redacted = _replace_folded(redacted, _PHONE, _REDACTED["phone"])
    return redacted


def contains_blocked_topic(text: str, topics: list[str]) -> str | None:
    """Return the first blocked topic found in text, or None."""
    haystack = text.casefold()
    for topic in topics:
        needle = topic.strip()
        if needle and needle.casefold() in haystack:
            return needle
    return None


def extract_json_schema(response_format: dict[str, Any] | None) -> dict[str, Any] | None:
    """Normalize OpenAI-style response_format into a JSON schema object."""
    if not response_format:
        return None
    kind = str(response_format.get("type") or "")
    if kind == "json_object":
        return {"type": "object"}
    if kind == "json_schema":
        schema = response_format.get("json_schema")
        if isinstance(schema, dict) and isinstance(schema.get("schema"), dict):
            return schema["schema"]
        if isinstance(schema, dict):
            return schema
    if isinstance(response_format.get("schema"), dict):
        return response_format["schema"]
    return None


def parse_json_output(content: str | None) -> Any:
    if content is None or not str(content).strip():
        raise TomatoValidationError("model output is not valid JSON", code="invalid_json_output")
    text = str(content).strip()
    if text.startswith("```"):
        lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise TomatoValidationError("model output is not valid JSON", code="invalid_json_output") from exc


def validate_json_schema(instance: Any, schema: dict[str, Any], path: str = "$") -> None:
    """Validate a subset of JSON Schema used by structured gateway outputs."""
    expected = schema.get("type")
    if expected == "object":
        if not isinstance(instance, dict):
            raise TomatoValidationError(f"{path} must be an object", code="json_schema_mismatch")
        required = schema.get("required") or []
        for key in required:
            if key not in instance:
                raise TomatoValidationError(
                    f"{path}.{key} is required", code="json_schema_mismatch"
                )
        properties = schema.get("properties") or {}
        if schema.get("additionalProperties") is False:
            extra = set(instance) - set(properties)
            if extra:
                raise TomatoValidationError(
                    f"{path} has unexpected fields", code="json_schema_mismatch"
                )
        for key, child in properties.items():
            if key in instance and isinstance(child, dict):
                validate_json_schema(instance[key], child, f"{path}.{key}")
        return
    if expected == "array":
        if not isinstance(instance, list):
            raise TomatoValidationError(f"{path} must be an array", code="json_schema_mismatch")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(instance):
                validate_json_schema(item, item_schema, f"{path}[{index}]")
        return
    if expected == "string" and not isinstance(instance, str):
        raise TomatoValidationError(f"{path} must be a string", code="json_schema_mismatch")
    if expected == "integer" and not isinstance(instance, int):
        raise TomatoValidationError(f"{path} must be an integer", code="json_schema_mismatch")
    if expected == "number" and not isinstance(instance, (int, float)):
        raise TomatoValidationError(f"{path} must be a number", code="json_schema_mismatch")
    if expected == "boolean" and not isinstance(instance, bool):
        raise TomatoValidationError(f"{path} must be a boolean", code="json_schema_mismatch")
    if expected == "null" and instance is not None:
        raise TomatoValidationError(f"{path} must be null", code="json_schema_mismatch")
    enum = schema.get("enum")
    if isinstance(enum, list) and instance not in enum:
        raise TomatoValidationError(f"{path} is not an allowed value", code="json_schema_mismatch")


def interpolate_prompt(template: str, variables: dict[str, Any]) -> str:
    rendered = template
    for key, value in variables.items():
        rendered = rendered.replace("{{" + str(key) + "}}", str(value))
        rendered = rendered.replace("{" + str(key) + "}", str(value))
    return rendered
