"""
Input guardrails for AI requests.

Validates and sanitizes input before sending to AI providers.
"""

import re
from typing import Any

from infrastructure.adapters.ai.guardrails.base import GuardrailChecker
from infrastructure.adapters.ai.types import GuardrailResult, GuardrailViolation


class InputGuardrails(GuardrailChecker):
    """
    Input validation and sanitization for AI requests.

    Responsibilities:
    - Validate input length and format
    - Check for prompt injection attempts
    - Sanitize unsafe content
    - Validate context and parameters
    """

    def __init__(
        self,
        max_length: int = 10000,
        enable_injection_detection: bool = True,
    ) -> None:
        self.max_length = max_length
        self.enable_injection_detection = enable_injection_detection

    def check(
        self,
        content: str,
        context: dict[str, Any] | None = None,
        *,
        allow_empty: bool = False,
    ) -> GuardrailResult:
        """Check input against guardrails.

        When ``allow_empty`` is True, blank or whitespace-only content does not raise an
        ``empty_content`` violation (used for optional operator fields in skill turns).
        """
        violations: list[GuardrailViolation] = []

        # Length validation
        if len(content) > self.max_length:
            violations.append(
                GuardrailViolation(
                    type="length_exceeded",
                    severity="high",
                    message=f"Input exceeds maximum length of {self.max_length} characters",
                    field="content",
                    details={"length": len(content), "max_length": self.max_length},
                )
            )

        # Empty content check
        if not allow_empty and not content.strip():
            violations.append(
                GuardrailViolation(
                    type="empty_content",
                    severity="high",
                    message="Input content is empty",
                    field="content",
                )
            )

        # Prompt injection detection
        if self.enable_injection_detection and self._detect_injection(content):
            violations.append(
                GuardrailViolation(
                    type="prompt_injection",
                    severity="critical",
                    message="Potential prompt injection detected",
                    field="content",
                )
            )

        return GuardrailResult(
            passed=len(violations) == 0,
            violations=violations,
            sanitized_input=self.sanitize(content) if violations else None,
        )

    def sanitize(self, content: str) -> str:
        """Sanitize input content."""
        # Remove leading/trailing whitespace
        sanitized = content.strip()

        # Remove excessive newlines
        while "\n\n\n" in sanitized:
            sanitized = sanitized.replace("\n\n\n", "\n\n")

        # Truncate if too long
        if len(sanitized) > self.max_length:
            sanitized = sanitized[: self.max_length]

        return sanitized

    def _detect_injection(self, content: str) -> bool:
        """
        Detect potential prompt injection attempts.

        Phrase-based only: avoid bare substrings like ``system:`` that appear in legitimate
        curriculum text (e.g. "operating system:").
        """
        content_lower = content.lower()
        injection_phrases = (
            "ignore previous instructions",
            "ignore all previous",
            "disregard previous",
            "disregard the above",
            "forget everything",
            "forget all previous",
            "new instructions:",
            "you are now a",
            "you must ignore",
            "override your instructions",
            "bypass your rules",
            "jailbreak",
        )
        if any(p in content_lower for p in injection_phrases):
            return True
        # Chat-style role hijack lines (multiline)
        if re.search(
            r"(?m)^\s*(system|assistant)\s*:\s*\S",
            content,
        ):
            return True
        return False
