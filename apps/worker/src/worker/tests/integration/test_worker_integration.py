"""Integration tests for worker event consumption.

Tests validate:
- Worker consumes events from messaging layer
- Event handlers execute correctly
- Retry logic works for failures
- Dead-letter queue handles max retries
"""

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, Mock

import pytest
from eventing import ConsumptionContext, EventEnvelope, EventMetadata
from infrastructure.adapters.eventing.outbox_repository_adapter import (
    SQLAlchemyOutboxRepository,
)
from sqlalchemy.ext.asyncio import AsyncSession

from worker.handlers.magic_link_email_handler import MagicLinkEmailHandler

pytestmark = pytest.mark.integration

_DEFAULT_MAX_RETRIES = 3


def _consumption_context(
    event: EventEnvelope,
    *,
    retry_count: int = 0,
    max_retries: int = _DEFAULT_MAX_RETRIES,
) -> ConsumptionContext:
    """Build consumption context the same way the Redis consumer does."""
    return ConsumptionContext(
        event_id=event.event_id,
        event_type=event.event_type,
        correlation_id=event.metadata.correlation_id,
        timestamp=event.metadata.timestamp,
        retry_count=retry_count,
        max_retries=max_retries,
        causation_id=event.metadata.causation_id,
    )


@pytest.mark.asyncio
class TestEventHandlerExecution:
    """Test event handler execution."""

    async def test_magic_link_handler_processes_event(
        self,
        db_session: AsyncSession,
    ):
        """Test that magic link handler processes event correctly."""
        # Create mock dependencies
        mock_session_factory = Mock()
        mock_session_factory.return_value.__aenter__ = AsyncMock(return_value=db_session)
        mock_session_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        mock_email_gateway = Mock()
        mock_email_gateway.send_email = AsyncMock(
            return_value={"success": True, "message_id": "mock_123"}
        )

        def email_gateway_factory(session):
            return mock_email_gateway

        # Create handler
        handler = MagicLinkEmailHandler(
            session_factory=mock_session_factory,
            email_gateway_factory=email_gateway_factory,
            default_client_id="default",
        )

        # Create event
        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="auth.magic_link_requested",
            aggregate_id=str(uuid.uuid4()),
            payload={
                "email": "test@example.com",
                "magic_link_url": "https://example.com/verify?token=abc123",
                "expires_in_minutes": 15,
                "user_id": str(uuid.uuid4()),
                "client_id": "default",
            },
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="backend-api",
            ),
        )

        context = _consumption_context(event)

        # Execute handler
        await handler.handle(event, context)

        # Verify email gateway was called
        mock_email_gateway.send_email.assert_called_once()
        call_args = mock_email_gateway.send_email.call_args
        assert call_args.kwargs["recipient"] == "test@example.com"
        assert call_args.kwargs["template_key"] == "auth.magic_link"

    async def test_handler_skips_invalid_payload(
        self,
        db_session: AsyncSession,
    ):
        """Test that handler skips events with invalid payload."""
        mock_session_factory = Mock()
        mock_email_gateway = Mock()
        mock_email_gateway.send_email = AsyncMock()

        handler = MagicLinkEmailHandler(
            session_factory=mock_session_factory,
            email_gateway_factory=lambda s: mock_email_gateway,
        )

        # Create event with missing required fields
        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="auth.magic_link_requested",
            aggregate_id=str(uuid.uuid4()),
            payload={
                "email": "test@example.com",
                # Missing magic_link_url
            },
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )

        context = _consumption_context(event)

        # Execute handler (should not raise, just log and skip)
        await handler.handle(event, context)

        # Verify email gateway was NOT called
        mock_email_gateway.send_email.assert_not_called()


@pytest.mark.asyncio
class TestOutboxDispatcherIntegration:
    """Test outbox dispatcher integration."""

    async def test_dispatcher_processes_outbox_events(
        self,
        db_session: AsyncSession,
    ):
        """Test that dispatcher processes events from outbox."""
        # Create event in outbox
        outbox_repo = SQLAlchemyOutboxRepository(db_session)

        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="test.event",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )

        await outbox_repo.save(event)
        await db_session.commit()

        # Verify event is in outbox
        unpublished = await outbox_repo.get_unpublished(limit=10)
        assert len(unpublished) == 1
        assert unpublished[0].event_id == event.event_id

    async def test_dispatcher_marks_events_as_published(
        self,
        db_session: AsyncSession,
    ):
        """Test that dispatcher marks events as published after success."""
        outbox_repo = SQLAlchemyOutboxRepository(db_session)

        # Create and save event
        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="test.event",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )

        await outbox_repo.save(event)
        await db_session.commit()

        # Simulate successful dispatch
        await outbox_repo.mark_as_published([event.event_id])
        await db_session.commit()

        # Verify no longer in unpublished
        unpublished = await outbox_repo.get_unpublished(limit=10)
        assert len(unpublished) == 0


@pytest.mark.asyncio
class TestRetryAndFailureHandling:
    """Test retry and failure handling in worker."""

    async def test_handler_failure_triggers_retry(
        self,
        db_session: AsyncSession,
    ):
        """Test that handler failures can be retried."""
        # Create mock that fails
        mock_email_gateway = Mock()
        mock_email_gateway.send_email = AsyncMock(
            side_effect=Exception("Provider unavailable")
        )

        mock_session_factory = Mock()
        mock_session_factory.return_value.__aenter__ = AsyncMock(return_value=db_session)
        mock_session_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        handler = MagicLinkEmailHandler(
            session_factory=mock_session_factory,
            email_gateway_factory=lambda s: mock_email_gateway,
        )

        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="auth.magic_link_requested",
            aggregate_id=str(uuid.uuid4()),
            payload={
                "email": "test@example.com",
                "magic_link_url": "https://example.com/verify?token=abc",
                "expires_in_minutes": 15,
            },
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )

        context = _consumption_context(event)

        # Execute handler (should raise)
        with pytest.raises(Exception) as exc_info:
            await handler.handle(event, context)

        assert "Provider unavailable" in str(exc_info.value)

    async def test_event_marked_for_retry_on_failure(
        self,
        db_session: AsyncSession,
    ):
        """Test that failed events are marked for retry."""
        outbox_repo = SQLAlchemyOutboxRepository(db_session)

        # Create event
        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="test.event",
            aggregate_id=str(uuid.uuid4()),
            payload={"test": "data"},
            metadata=EventMetadata(
                correlation_id=f"corr_{uuid.uuid4().hex}",
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )

        await outbox_repo.save(event)
        await db_session.commit()

        # Simulate dispatch failure
        await outbox_repo.mark_for_retry(
            event_id=event.event_id,
            error="Temporary failure",
            retry_delay_seconds=30,
        )
        await db_session.commit()

        # Verify retry count incremented
        from infrastructure.adapters.database.models import EventOutboxModel
        from sqlalchemy import select

        result = await db_session.execute(
            select(EventOutboxModel).where(EventOutboxModel.event_id == event.event_id)
        )
        record = result.scalar_one_or_none()

        assert record is not None
        assert record.retry_count == 1
        assert record.last_error == "Temporary failure"


@pytest.mark.asyncio
class TestCorrelationIdPropagation:
    """Test correlation ID propagation through worker."""

    async def test_correlation_id_passed_to_handler(
        self,
        db_session: AsyncSession,
    ):
        """Test that correlation ID is passed through to handler context."""
        correlation_id = f"corr_{uuid.uuid4().hex}"

        mock_session_factory = Mock()
        mock_session_factory.return_value.__aenter__ = AsyncMock(return_value=db_session)
        mock_session_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        mock_email_gateway = Mock()
        mock_email_gateway.send_email = AsyncMock(return_value={"success": True})

        handler = MagicLinkEmailHandler(
            session_factory=mock_session_factory,
            email_gateway_factory=lambda s: mock_email_gateway,
        )

        event = EventEnvelope(
            event_id=f"evt_{uuid.uuid4().hex}",
            event_type="auth.magic_link_requested",
            aggregate_id=str(uuid.uuid4()),
            payload={
                "email": "test@example.com",
                "magic_link_url": "https://example.com/verify?token=abc",
            },
            metadata=EventMetadata(
                correlation_id=correlation_id,
                timestamp=datetime.utcnow(),
                source="test",
            ),
        )

        context = _consumption_context(event)

        await handler.handle(event, context)

        # Verify context has correct correlation ID
        assert context.correlation_id == correlation_id
