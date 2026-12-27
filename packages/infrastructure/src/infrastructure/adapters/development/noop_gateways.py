"""No-op gateway implementations for development."""

from typing import Any


class NoopEventPublisher:
    """Placeholder event publisher."""

    async def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        pass

    async def publish_batch(self, events: list[dict[str, Any]]) -> None:
        pass
