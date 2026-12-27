"""
Tests for EventSerializer.

Tests serialization and deserialization of event envelopes.
"""

import json
from datetime import datetime

from eventing import EventEnvelope, EventMetadata

from infrastructure.adapters.eventing.redis.serializer import EventSerializer


class TestEventSerializer:
    """Test event serialization and deserialization."""

    def test_serialize_complete_event(self) -> None:
        """Test serializing an event with all fields populated."""
        metadata = EventMetadata(
            correlation_id="corr-123",
            causation_id="cause-456",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
            user_id="user-789",
            source="backend-api",
        )

        event = EventEnvelope(
            event_id="evt-001",
            event_type="auth.magic_link_requested",
            aggregate_id="agg-001",
            payload={"email": "test@example.com", "action": "login"},
            metadata=metadata,
        )

        result = EventSerializer.serialize(event)

        assert result["version"] == "1.0"
        assert result["event_id"] == "evt-001"
        assert result["event_type"] == "auth.magic_link_requested"
        assert result["aggregate_id"] == "agg-001"
        assert result["correlation_id"] == "corr-123"
        assert result["causation_id"] == "cause-456"
        assert result["timestamp"] == "2024-01-15T10:30:00"
        assert result["user_id"] == "user-789"
        assert result["source"] == "backend-api"
        assert result["traceparent"] == ""
        assert result["tracestate"] == ""

        # Payload should be JSON string
        payload = json.loads(result["payload"])
        assert payload["email"] == "test@example.com"
        assert payload["action"] == "login"

    def test_serialize_minimal_event(self) -> None:
        """Test serializing an event with minimal fields."""
        metadata = EventMetadata(
            correlation_id="corr-123",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
        )

        event = EventEnvelope(
            event_id="evt-001",
            event_type="test.event",
            aggregate_id="agg-001",
            payload={},
            metadata=metadata,
        )

        result = EventSerializer.serialize(event)

        assert result["event_id"] == "evt-001"
        assert result["causation_id"] == ""
        assert result["user_id"] == ""
        assert result["source"] == ""

    def test_deserialize_complete_message(self) -> None:
        """Test deserializing a complete Redis message."""
        message_data = {
            "version": "1.0",
            "event_id": "evt-001",
            "event_type": "auth.magic_link_requested",
            "aggregate_id": "agg-001",
            "payload": json.dumps({"email": "test@example.com"}),
            "correlation_id": "corr-123",
            "causation_id": "cause-456",
            "timestamp": "2024-01-15T10:30:00",
            "user_id": "user-789",
            "source": "backend-api",
        }

        event = EventSerializer.deserialize(message_data)

        assert event.event_id == "evt-001"
        assert event.event_type == "auth.magic_link_requested"
        assert event.aggregate_id == "agg-001"
        assert event.payload["email"] == "test@example.com"
        assert event.metadata.correlation_id == "corr-123"
        assert event.metadata.causation_id == "cause-456"
        assert event.metadata.user_id == "user-789"
        assert event.metadata.source == "backend-api"

    def test_deserialize_minimal_message(self) -> None:
        """Test deserializing a minimal Redis message."""
        message_data = {
            "event_id": "evt-001",
            "event_type": "test.event",
            "aggregate_id": "agg-001",
            "payload": "{}",
            "correlation_id": "corr-123",
            "causation_id": "",
            "timestamp": "2024-01-15T10:30:00",
            "user_id": "",
            "source": "",
        }

        event = EventSerializer.deserialize(message_data)

        assert event.event_id == "evt-001"
        assert event.metadata.causation_id is None
        assert event.metadata.user_id is None
        assert event.metadata.source is None

    def test_validate_format_valid_message(self) -> None:
        """Test validation of valid message format."""
        message_data = {
            "event_id": "evt-001",
            "event_type": "test.event",
            "aggregate_id": "agg-001",
            "payload": "{}",
            "correlation_id": "corr-123",
            "timestamp": "2024-01-15T10:30:00",
        }

        assert EventSerializer.validate_format(message_data) is True

    def test_validate_format_missing_field(self) -> None:
        """Test validation fails when required field is missing."""
        message_data = {
            "event_id": "evt-001",
            "event_type": "test.event",
            # Missing aggregate_id
            "payload": "{}",
            "correlation_id": "corr-123",
            "timestamp": "2024-01-15T10:30:00",
        }

        assert EventSerializer.validate_format(message_data) is False

    def test_validate_format_invalid_json_payload(self) -> None:
        """Test validation fails when payload is not valid JSON."""
        message_data = {
            "event_id": "evt-001",
            "event_type": "test.event",
            "aggregate_id": "agg-001",
            "payload": "not valid json{",
            "correlation_id": "corr-123",
            "timestamp": "2024-01-15T10:30:00",
        }

        assert EventSerializer.validate_format(message_data) is False

    def test_roundtrip_serialization(self) -> None:
        """Test that serialize -> deserialize produces equivalent event."""
        original_metadata = EventMetadata(
            correlation_id="corr-123",
            causation_id="cause-456",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
            user_id="user-789",
            source="backend-api",
        )

        original_event = EventEnvelope(
            event_id="evt-001",
            event_type="test.event",
            aggregate_id="agg-001",
            payload={"key": "value", "count": 42},
            metadata=original_metadata,
        )

        # Serialize
        serialized = EventSerializer.serialize(original_event)

        # Deserialize
        deserialized = EventSerializer.deserialize(serialized)

        # Compare
        assert deserialized.event_id == original_event.event_id
        assert deserialized.event_type == original_event.event_type
        assert deserialized.aggregate_id == original_event.aggregate_id
        assert deserialized.payload == original_event.payload
        assert deserialized.metadata.correlation_id == original_event.metadata.correlation_id
        assert deserialized.metadata.causation_id == original_event.metadata.causation_id
        assert deserialized.metadata.user_id == original_event.metadata.user_id
        assert deserialized.metadata.source == original_event.metadata.source
        assert deserialized.metadata.traceparent == original_event.metadata.traceparent
        assert deserialized.metadata.tracestate == original_event.metadata.tracestate

    def test_serialize_deserialize_w3c_trace_context(self) -> None:
        """W3C trace headers round-trip through Redis string format."""
        metadata = EventMetadata(
            correlation_id="corr-tp",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
            traceparent="00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
            tracestate="vendor=value",
        )
        event = EventEnvelope(
            event_id="evt-tp",
            event_type="test.trace",
            aggregate_id="agg-tp",
            payload={},
            metadata=metadata,
        )
        wire = EventSerializer.serialize(event)
        back = EventSerializer.deserialize(wire)
        assert back.metadata.traceparent == metadata.traceparent
        assert back.metadata.tracestate == metadata.tracestate

    def test_get_version(self) -> None:
        """Test extracting version from message."""
        message_data = {"version": "1.0"}
        assert EventSerializer.get_version(message_data) == "1.0"

        message_data_no_version = {}
        assert EventSerializer.get_version(message_data_no_version) is None
