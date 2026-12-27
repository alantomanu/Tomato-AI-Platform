"""
Output guardrails for AI responses.

Validates AI-generated content before returning to application layer.
"""

import re
from typing import Any

from infrastructure.adapters.ai.guardrails.base import GuardrailChecker
from infrastructure.adapters.ai.types import GuardrailResult, GuardrailViolation


class OutputGuardrails(GuardrailChecker):
    """
    Output validation and filtering for AI responses.

    Responsibilities:
    - Check for harmful or inappropriate content
    - Validate response format and structure
    - Filter sensitive information leakage
    - Ensure response quality standards
    """

    def __init__(
        self,
        enable_content_filtering: bool = True,
        enable_pii_detection: bool = True,
        enable_secret_leak_heuristic: bool = True,
    ) -> None:
        self.enable_content_filtering = enable_content_filtering
        self.enable_pii_detection = enable_pii_detection
        self.enable_secret_leak_heuristic = enable_secret_leak_heuristic

    def check(
        self,
        content: str,
        context: dict[str, Any] | None = None,
        *,
        allow_empty: bool = False,
    ) -> GuardrailResult:
        """Check output against guardrails.

        ``allow_empty`` allows blank model output without an ``empty_response`` violation
        (some skill stages tolerate an empty string before higher-level validation).
        """
        violations: list[GuardrailViolation] = []

        # Empty response check
        if not allow_empty and not content.strip():
            violations.append(
                GuardrailViolation(
                    type="empty_response",
                    severity="high",
                    message="AI response is empty",
                )
            )

        # Content filtering
        if self.enable_content_filtering and self._contains_inappropriate_content(content):
            violations.append(
                GuardrailViolation(
                    type="inappropriate_content",
                    severity="critical",
                    message="Response contains inappropriate content",
                )
            )

        # PII detection
        if self.enable_pii_detection and self._contains_pii(content):
            violations.append(
                GuardrailViolation(
                    type="pii_detected",
                    severity="high",
                    message="Response may contain personally identifiable information",
                )
            )

        if (
            self.enable_secret_leak_heuristic
            and content.strip()
            and self._looks_like_leaked_credential(content)
        ):
            violations.append(
                GuardrailViolation(
                    type="credential_leak_heuristic",
                    severity="critical",
                    message="Response may echo API keys or cloud credentials",
                )
            )

        return GuardrailResult(
            passed=len(violations) == 0,
            violations=violations,
            sanitized_input=self.sanitize(content) if violations else None,
        )

    def sanitize(self, content: str) -> str:
        """Sanitize output content."""
        # Remove sensitive patterns
        sanitized = content

        # Strip markdown code fence artifacts if present
        if sanitized.startswith("```") and sanitized.endswith("```"):
            lines = sanitized.split("\n")
            sanitized = "\n".join(lines[1:-1])

        return sanitized.strip()

    def _contains_inappropriate_content(self, content: str) -> bool:
        """
        Check for inappropriate content.

        This is a simplified implementation. Production systems should use
        dedicated content moderation APIs.
        """
        # Placeholder for content moderation
        # In production, integrate with services like:
        # - OpenAI Moderation API
        # - Azure Content Safety
        # - Custom ML models
        return False

    def _contains_pii(self, content: str) -> bool:
        """
        Check for personally identifiable information.

        This is a simplified implementation. Production systems should use
        dedicated PII detection services.
        """
        # Placeholder for PII detection
        # In production, integrate with services like:
        # - AWS Comprehend PII detection
        # - Microsoft Presidio
        # - Custom regex patterns
        return False

    def _looks_like_leaked_credential(self, content: str) -> bool:
        """Heuristic: block common secret shapes echoed from training or pasted context."""
        if re.search(r"\bsk-[a-zA-Z0-9]{24,}\b", content):
            return True
        if re.search(r"\bAKIA[0-9A-Z]{16}\b", content):
            return True
        if re.search(r"\bghp_[a-zA-Z0-9]{30,}\b", content):
            return True
        return False
