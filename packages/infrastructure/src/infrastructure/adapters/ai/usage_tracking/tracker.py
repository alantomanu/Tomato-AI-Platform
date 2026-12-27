"""
Token usage tracking implementation.
"""

from datetime import datetime
from typing import Protocol

from infrastructure.adapters.ai.types import TokenUsage


class UsageStore(Protocol):
    """Protocol for usage storage backends."""

    def record_usage(self, usage: TokenUsage) -> None:
        """Record token usage."""
        ...

    def get_usage_by_model(
        self, model: str, start_date: datetime | None = None, end_date: datetime | None = None
    ) -> list[TokenUsage]:
        """Get usage statistics by model."""
        ...

    def get_total_usage(
        self, start_date: datetime | None = None, end_date: datetime | None = None
    ) -> dict[str, int]:
        """Get total usage statistics."""
        ...


class UsageTracker:
    """
    Tracks token usage for AI interactions.

    Responsibilities:
    - Record token consumption per request
    - Track usage by model
    - Aggregate usage statistics
    - Support multiple storage backends
    """

    def __init__(self, store: UsageStore | None = None) -> None:
        """
        Initialize usage tracker.

        Args:
            store: Optional storage backend for persistence
        """
        self.store = store
        self._in_memory_usage: list[TokenUsage] = []

    def track(self, usage: TokenUsage) -> None:
        """
        Track token usage.

        Args:
            usage: Token usage information
        """
        self._in_memory_usage.append(usage)

        if self.store:
            self.store.record_usage(usage)

    def get_session_usage(self) -> list[TokenUsage]:
        """Get usage for current session."""
        return self._in_memory_usage.copy()

    def get_session_totals(self) -> dict[str, int]:
        """Get total tokens used in current session."""
        total_prompt = sum(u.prompt_tokens for u in self._in_memory_usage)
        total_completion = sum(u.completion_tokens for u in self._in_memory_usage)
        total = sum(u.total_tokens for u in self._in_memory_usage)

        return {
            "prompt_tokens": total_prompt,
            "completion_tokens": total_completion,
            "total_tokens": total,
        }

    def get_usage_by_model(self, model: str) -> list[TokenUsage]:
        """Get usage statistics for a specific model."""
        return [u for u in self._in_memory_usage if u.model == model]

    def reset_session(self) -> None:
        """Reset session usage tracking."""
        self._in_memory_usage.clear()
