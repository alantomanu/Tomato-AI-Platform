"""
Base classes for guardrail implementations.
"""

from abc import ABC, abstractmethod
from typing import Any

from infrastructure.adapters.ai.types import GuardrailResult


class GuardrailChecker(ABC):
    """Base class for guardrail checkers."""

    @abstractmethod
    def check(self, content: str, context: dict[str, Any] | None = None) -> GuardrailResult:
        """
        Check content against guardrails.

        Args:
            content: The content to check
            context: Optional context for the check

        Returns:
            GuardrailResult with pass/fail status and violations
        """
        pass

    @abstractmethod
    def sanitize(self, content: str) -> str:
        """
        Sanitize content to meet guardrail requirements.

        Args:
            content: The content to sanitize

        Returns:
            Sanitized content
        """
        pass
