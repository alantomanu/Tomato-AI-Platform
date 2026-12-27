"""No-op event publisher for routes not yet wired to real messaging."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

from eventing.interfaces import EventPublisher
from eventing.types import PublishConfig, PublishResult


class NoOpEventPublisher:
    async def publish(
        self,
        event: Any,
        config: PublishConfig | None = None,  # noqa: ARG002
    ) -> PublishResult:
        return PublishResult(
            event_id=str(getattr(event, "event_id", "noop")),
            published=True,
            timestamp=datetime.now(UTC),
        )

    async def publish_batch(
        self,
        events: list[Any],
        config: PublishConfig | None = None,  # noqa: ARG002
    ) -> list[PublishResult]:
        now = datetime.now(UTC)
        return [
            PublishResult(
                event_id=getattr(e, "event_id", "noop"),
                published=True,
                timestamp=now,
            )
            for e in events
        ]


def get_noop_event_publisher() -> EventPublisher:
    return cast(EventPublisher, NoOpEventPublisher())
