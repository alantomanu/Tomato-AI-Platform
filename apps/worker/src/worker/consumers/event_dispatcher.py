"""
Event dispatcher for routing events to handlers.

Implements retry logic and error handling for event processing.
"""

import asyncio
import logging

from eventing import ConsumptionContext, EventEnvelope, EventHandler
from infrastructure.adapters.email.exceptions import EmailPermanentError

logger = logging.getLogger(__name__)


class EventDispatcher:
    """
    Dispatches events to registered handlers with retry logic.

    Responsibilities:
    - Route events to appropriate handlers
    - Handle errors gracefully
    - Implement retry with exponential backoff
    - Log all processing attempts
    - Ensure idempotency tracking
    """

    def __init__(
        self,
        max_retries: int = 3,
        initial_retry_delay: float = 1.0,
        max_retry_delay: float = 60.0,
    ) -> None:
        """
        Initialize event dispatcher.

        Args:
            max_retries: Maximum number of retry attempts
            initial_retry_delay: Initial delay between retries in seconds
            max_retry_delay: Maximum delay between retries in seconds
        """
        self._handlers: dict[str, EventHandler] = {}
        self.max_retries = max_retries
        self.initial_retry_delay = initial_retry_delay
        self.max_retry_delay = max_retry_delay

    def register(self, event_type: str, handler: EventHandler) -> None:
        """
        Register a handler for a specific event type.

        Args:
            event_type: Type of events this handler processes
            handler: Handler function
        """
        self._handlers[event_type] = handler
        logger.info(f"Registered handler for event type: {event_type}")

    async def dispatch(self, event: EventEnvelope, context: ConsumptionContext) -> None:
        """
        Dispatch an event to its registered handler with retry logic.

        Args:
            event: Event envelope to dispatch
            context: Consumption context with retry information

        Raises:
            Exception: If handler fails after max retries
        """
        handler = self._handlers.get(event.event_type)

        if not handler:
            logger.warning(
                f"No handler registered for event type: {event.event_type}",
                extra={"event_id": event.event_id, "event_type": event.event_type},
            )
            return

        retry_count = context.retry_count
        last_error: Exception | None = None

        while retry_count <= self.max_retries:
            try:
                logger.info(
                    f"Processing event {event.event_id} (attempt {retry_count + 1}/{self.max_retries + 1})",
                    extra={
                        "event_id": event.event_id,
                        "event_type": event.event_type,
                        "retry_count": retry_count,
                        "correlation_id": context.correlation_id,
                    },
                )

                # Call handler
                await handler(event, context)

                logger.info(
                    f"Successfully processed event {event.event_id}",
                    extra={
                        "event_id": event.event_id,
                        "event_type": event.event_type,
                        "retry_count": retry_count,
                    },
                )
                return

            except EmailPermanentError as e:
                logger.error(
                    "Permanent email failure; skipping dispatcher retries "
                    f"(event {event.event_id}): {e}",
                    extra={
                        "event_id": event.event_id,
                        "event_type": event.event_type,
                        "error": str(e),
                    },
                    exc_info=True,
                )
                raise

            except Exception as e:
                last_error = e
                retry_count += 1

                logger.error(
                    f"Error processing event {event.event_id} (attempt {retry_count}/{self.max_retries + 1}): {e}",
                    extra={
                        "event_id": event.event_id,
                        "event_type": event.event_type,
                        "retry_count": retry_count,
                        "error": str(e),
                    },
                    exc_info=True,
                )

                if retry_count <= self.max_retries:
                    # Calculate exponential backoff delay
                    delay = min(
                        self.initial_retry_delay * (2 ** (retry_count - 1)),
                        self.max_retry_delay,
                    )
                    logger.info(
                        f"Retrying event {event.event_id} after {delay:.2f}s",
                        extra={"event_id": event.event_id, "delay": delay},
                    )
                    await asyncio.sleep(delay)

        # All retries exhausted
        logger.error(
            f"Failed to process event {event.event_id} after {self.max_retries + 1} attempts",
            extra={
                "event_id": event.event_id,
                "event_type": event.event_type,
                "final_error": str(last_error),
            },
        )

        # Re-raise the last error to mark as failed
        if last_error:
            raise last_error

    def get_registered_event_types(self) -> list[str]:
        """
        Get all registered event types.

        Returns:
            List of event type strings
        """
        return list(self._handlers.keys())
