"""
Tests for usage tracking.
"""

from datetime import datetime

from infrastructure.adapters.ai.types import TokenUsage
from infrastructure.adapters.ai.usage_tracking.tracker import UsageTracker


class TestUsageTracker:
    """Test usage tracker."""

    def test_track_records_usage(self) -> None:
        """Test that tracking records usage."""
        tracker = UsageTracker()
        usage = TokenUsage(
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            model="gpt-4",
            timestamp=datetime.now(),
        )

        tracker.track(usage)
        session_usage = tracker.get_session_usage()

        assert len(session_usage) == 1
        assert session_usage[0] == usage

    def test_get_session_totals(self) -> None:
        """Test getting session totals."""
        tracker = UsageTracker()

        # Track multiple usages
        tracker.track(
            TokenUsage(
                prompt_tokens=100,
                completion_tokens=50,
                total_tokens=150,
                model="gpt-4",
                timestamp=datetime.now(),
            )
        )
        tracker.track(
            TokenUsage(
                prompt_tokens=200,
                completion_tokens=100,
                total_tokens=300,
                model="gpt-4",
                timestamp=datetime.now(),
            )
        )

        totals = tracker.get_session_totals()

        assert totals["prompt_tokens"] == 300
        assert totals["completion_tokens"] == 150
        assert totals["total_tokens"] == 450

    def test_get_usage_by_model(self) -> None:
        """Test getting usage by model."""
        tracker = UsageTracker()

        tracker.track(
            TokenUsage(
                prompt_tokens=100,
                completion_tokens=50,
                total_tokens=150,
                model="gpt-4",
                timestamp=datetime.now(),
            )
        )
        tracker.track(
            TokenUsage(
                prompt_tokens=50,
                completion_tokens=25,
                total_tokens=75,
                model="gpt-3.5-turbo",
                timestamp=datetime.now(),
            )
        )

        gpt4_usage = tracker.get_usage_by_model("gpt-4")

        assert len(gpt4_usage) == 1
        assert gpt4_usage[0].model == "gpt-4"

    def test_reset_session_clears_usage(self) -> None:
        """Test that resetting clears usage."""
        tracker = UsageTracker()

        tracker.track(
            TokenUsage(
                prompt_tokens=100,
                completion_tokens=50,
                total_tokens=150,
                model="gpt-4",
                timestamp=datetime.now(),
            )
        )

        tracker.reset_session()

        assert len(tracker.get_session_usage()) == 0
