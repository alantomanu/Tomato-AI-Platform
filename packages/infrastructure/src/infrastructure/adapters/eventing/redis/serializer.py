"""
Event serialization/deserialization for Redis messaging.

Provides consistent event format transformation between:
- EventEnvelope (gateway abstraction) ↔ Redis message format

Ensures backward compatibility and version support.
"""

import json
import logging
from datetime import datetime

from eventing import EventEnvelope, EventMetadata

logger = logging.getLogger(__name__)


class EventSerializer:
    """
    Event serializer for Redis messaging.

    Responsibilities:
    - Serialize EventEnvelope to Redis-compatible format
    - Deserialize Redis messages back to EventEnvelope
    - Ensure consistent field mapping
    - Support versioning and backward compatibility
    - Handle encoding edge cases

    Format:
    - All fields as strings for Redis Streams compatibility
    - Nested payload as JSON string
    - ISO 8601 timestamps
    - Empty strings for null values (Redis doesn't support null)

    Architecture Rules:
    - Must not contain business logic
    - Should be stateless
    - Format must be stable and versionable
    - Must handle all EventEnvelope fields
    """

    VERSION = "1.0"

    @staticmethod
    def serialize(event: EventEnvelope) -> dict[str, str]:
        """
        Serialize EventEnvelope to Redis message format.

        Converts EventEnvelope to flat string dictionary suitable
        for Redis Streams XADD command.

        Args:
            event: Event envelope to serialize

        Returns:
            Dictionary with string keys and values for Redis

        Raises:
            Exception: If serialization fails
        """
        try:
            return {
                "version": EventSerializer.VERSION,
                "event_id": event.event_id,
                "event_type": event.event_type,
                "aggregate_id": event.aggregate_id,
                "payload": json.dumps(event.payload, default=str),
                "correlation_id": event.metadata.correlation_id,
                "causation_id": event.metadata.causation_id or "",
                "timestamp": event.metadata.timestamp.isoformat(),
                "user_id": event.metadata.user_id or "",
                "source": event.metadata.source or "",
                "traceparent": event.metadata.traceparent or "",
                "tracestate": event.metadata.tracestate or "",
            }
        except Exception as e:
            logger.error(
                f"Failed to serialize event {event.event_id}: {e}",
                exc_info=True,
                extra={
                    "event_id": event.event_id,
                    "event_type": event.event_type,
                },
            )
            raise

    @staticmethod
    def deserialize(message_data: dict[str, str]) -> EventEnvelope:
        """
        Deserialize Redis message to EventEnvelope.

        Converts Redis Streams message back to EventEnvelope format
        suitable for processing by handlers.

        Args:
            message_data: Raw message data from Redis

        Returns:
            EventEnvelope

        Raises:
            Exception: If deserialization fails
        """
        try:
            # Parse payload from JSON string
            payload_str = message_data.get("payload", "{}")
            payload = json.loads(payload_str) if payload_str else {}

            # Parse timestamp
            timestamp_str = message_data.get("timestamp")
            if timestamp_str:
                timestamp = datetime.fromisoformat(timestamp_str)
            else:
                logger.warning(
                    "Missing timestamp in message, using current time",
                    extra={"event_id": message_data.get("event_id", "unknown")},
                )
                timestamp = datetime.utcnow()

            # Build metadata
            metadata = EventMetadata(
                correlation_id=message_data.get("correlation_id", ""),
                causation_id=EventSerializer._parse_optional(
                    message_data.get("causation_id")
                ),
                timestamp=timestamp,
                user_id=EventSerializer._parse_optional(
                    message_data.get("user_id")
                ),
                source=EventSerializer._parse_optional(
                    message_data.get("source")
                ),
                traceparent=EventSerializer._parse_optional(
                    message_data.get("traceparent")
                ),
                tracestate=EventSerializer._parse_optional(
                    message_data.get("tracestate")
                ),
            )

            # Build envelope
            return EventEnvelope(
                event_id=message_data.get("event_id", ""),
                event_type=message_data.get("event_type", ""),
                aggregate_id=message_data.get("aggregate_id", ""),
                payload=payload,
                metadata=metadata,
            )

        except Exception as e:
            logger.error(
                f"Failed to deserialize message: {e}",
                exc_info=True,
                extra={
                    "event_id": message_data.get("event_id", "unknown"),
                    "event_type": message_data.get("event_type", "unknown"),
                },
            )
            raise

    @staticmethod
    def _parse_optional(value: str | None) -> str | None:
        """
        Parse optional field from Redis message.

        Converts empty strings to None for optional fields.

        Args:
            value: Field value from Redis

        Returns:
            None if empty/missing, otherwise the value
        """
        if not value or value == "":
            return None
        return value

    @staticmethod
    def validate_format(message_data: dict[str, str]) -> bool:
        """
        Validate message format before deserialization.

        Checks for required fields and format consistency.

        Args:
            message_data: Message data to validate

        Returns:
            True if valid, False otherwise
        """
        required_fields = [
            "event_id",
            "event_type",
            "aggregate_id",
            "payload",
            "correlation_id",
            "timestamp",
        ]

        for field in required_fields:
            if field not in message_data:
                logger.warning(
                    f"Missing required field: {field}",
                    extra={
                        "event_id": message_data.get("event_id", "unknown"),
                        "missing_field": field,
                    },
                )
                return False

        # Validate payload is valid JSON
        try:
            payload_str = message_data.get("payload", "{}")
            json.loads(payload_str)
        except json.JSONDecodeError as e:
            logger.warning(
                f"Invalid JSON payload: {e}",
                extra={
                    "event_id": message_data.get("event_id", "unknown"),
                },
            )
            return False

        return True

    @staticmethod
    def get_version(message_data: dict[str, str]) -> str | None:
        """
        Extract version from message for backward compatibility.

        Args:
            message_data: Message data

        Returns:
            Version string or None if not present
        """
        return message_data.get("version")
