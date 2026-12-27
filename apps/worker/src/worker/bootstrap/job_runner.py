"""Worker runtime loop for background-jobs."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from logging import Logger
from typing import Any


@dataclass(frozen=True)
class WorkerJobRunner:
    """
    Coordinates worker services with no business logic.

    Responsibilities:
    - Start event consumer for handling published events
    - Start outbox dispatcher for reliable event publishing
    - Coordinate graceful shutdown
    - Log lifecycle events
    """

    event_consumer: Any
    event_dispatcher: Any
    outbox_dispatcher: Any
    logger: Logger
    service_name: str
    environment: str

    def run_forever(self) -> None:
        """Worker entrypoint - starts async services."""
        self.logger.info(
            "Worker starting",
            extra={"service": self.service_name, "environment": self.environment},
        )

        asyncio.run(self._run_async())

    async def _run_async(self) -> None:
        """Async worker loop coordinating multiple services."""
        try:
            await self._subscribe_to_events()

            consumer_task = asyncio.create_task(
                self.event_consumer.start(), name="event-consumer"
            )
            dispatcher_task = asyncio.create_task(
                self.outbox_dispatcher.start(), name="outbox-dispatcher"
            )

            self.logger.info(
                "Worker services started",
                extra={
                    "services": ["event-consumer", "outbox-dispatcher"],
                },
            )

            await asyncio.gather(consumer_task, dispatcher_task)

        except KeyboardInterrupt:
            self.logger.info("Shutting down worker...")
            await self.event_consumer.stop()
            await self.outbox_dispatcher.stop()
        except Exception as e:
            self.logger.error(f"Worker error: {e}", exc_info=True)
            await self.event_consumer.stop()
            await self.outbox_dispatcher.stop()
            raise

    async def _subscribe_to_events(self) -> None:
        """Subscribe to all registered event types."""
        registered_types = self.event_dispatcher.get_registered_event_types()

        for event_type in registered_types:

            async def make_handler(et: str) -> Any:
                async def handler(event: Any, context: Any) -> None:
                    await self.event_dispatcher.dispatch(event, context)

                return handler

            handler = await make_handler(event_type)
            await self.event_consumer.subscribe(event_type, handler)

        self.logger.info(
            f"Subscribed to {len(registered_types)} event types",
            extra={"event_types": registered_types},
        )
