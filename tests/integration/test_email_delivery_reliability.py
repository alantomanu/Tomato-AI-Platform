"""
Integration tests for email delivery reliability.

Tests comprehensive reliability scenarios:
- Transient provider failures with retry
- Permanent failures without retry
- Timeout handling
- Duplicate prevention via idempotency tracking
- Correlation ID tracking
- Error classification
- Worker restart recovery
"""

import asyncio
import smtplib
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.adapters.email.exceptions import (
    EmailPermanentError,
    EmailTimeoutError,
    EmailTransientError,
)
from infrastructure.adapters.email.gateway import EmailGatewayImpl
from infrastructure.adapters.email.gateway_with_idempotency import (
    EmailGatewayWithIdempotency,
)
from infrastructure.adapters.email.renderer import JinjaTemplateRenderer


@pytest.fixture
def mock_email_template():
    """Create mock email template."""

    class MockTemplate:
        id = uuid.uuid4()
        client_id = "default"
        template_key = "test.email"
        subject = "Test {{ subject_var }}"
        body_html = "<p>Test {{ body_var }}</p>"
        body_text = "Test {{ body_var }}"
        version = 1

    return MockTemplate()


@pytest.fixture
def mock_email_config():
    """Create mock email delivery config."""

    class MockConfig:
        id = uuid.uuid4()
        client_id = "default"
        from_email = "test@example.com"
        from_name = "Test Sender"
        reply_to = "reply@example.com"
        bcc_list = ["bcc@example.com"]
        cc_list = []

    return MockConfig()


@pytest.fixture
def mock_template_repo(mock_email_template):
    """Create mock template repository."""
    repo = MagicMock()
    repo.get_by_key = AsyncMock(return_value=mock_email_template)
    return repo


@pytest.fixture
def mock_config_repo(mock_email_config):
    """Create mock config repository."""
    repo = MagicMock()
    repo.get_by_client_id = AsyncMock(return_value=mock_email_config)
    return repo


@pytest.mark.asyncio
class TestSMTPProviderReliability:
    """Test SMTP provider error handling and classification."""

    async def test_timeout_raises_timeout_error(self, mock_template_repo, mock_config_repo):
        """Test that SMTP timeout raises EmailTimeoutError."""
        from infrastructure.adapters.email.smtp_provider import SMTPProviderAdapter

        # Create provider with short timeout
        provider = SMTPProviderAdapter(
            smtp_host="smtp.example.com",
            smtp_port=587,
            timeout_seconds=0.001,  # Very short for testing
        )

        # Create gateway
        gateway = EmailGatewayImpl(
            template_repository=mock_template_repo,
            config_repository=mock_config_repo,
            provider_adapter=provider,
        )

        # Attempt send (should timeout)
        with pytest.raises(EmailTimeoutError):
            await gateway.send_email(
                recipient="test@example.com",
                template_key="test.email",
                payload={"variables": {"subject_var": "Test", "body_var": "Test"}},
            )

    async def test_smtp_data_error_550_classified_as_permanent(self):
        """SMTPDataError is an OSError subclass; it must not be caught as a generic network error."""
        from infrastructure.adapters.email.smtp_provider import SMTPProviderAdapter

        assert issubclass(smtplib.SMTPDataError, OSError)

        provider = SMTPProviderAdapter(
            smtp_host="smtp.example.com",
            smtp_port=587,
        )
        email = {
            "to": "user@example.com",
            "subject": "Test",
            "from_email": "noreply@example.com",
            "body_text": "hello",
            "correlation_id": "test-corr",
        }

        async def raise_sender_identity_error(*_a: object, **_kw: object) -> None:
            raise smtplib.SMTPDataError(
                550,
                b"The from address does not match a verified Sender Identity.",
            )

        with patch(
            "infrastructure.adapters.email.smtp_provider.asyncio.to_thread",
            side_effect=raise_sender_identity_error,
        ):
            with pytest.raises(EmailPermanentError) as exc_info:
                await provider.send(email)

        assert "550" in str(exc_info.value)

    async def test_transient_error_classification(self):
        """Test that transient SMTP errors are classified correctly."""
        from infrastructure.adapters.email.smtp_provider import SMTPProviderAdapter

        provider = SMTPProviderAdapter(
            smtp_host="smtp.example.com",
            smtp_port=587,
        )

        # Test transient error codes
        assert provider._extract_smtp_error_code("421 Service not available") == 421
        assert provider._extract_smtp_error_code("450 Mailbox unavailable") == 450
        assert provider._extract_smtp_error_code("(451, b'Local error')") == 451

    async def test_permanent_error_classification(self):
        """Test that permanent SMTP errors are classified correctly."""
        from infrastructure.adapters.email.smtp_provider import SMTPProviderAdapter

        provider = SMTPProviderAdapter(
            smtp_host="smtp.example.com",
            smtp_port=587,
        )

        # Test permanent error codes
        assert provider._extract_smtp_error_code("550 User not found") == 550
        assert provider._extract_smtp_error_code("(553, b'Invalid mailbox')") == 553
        assert provider._extract_smtp_error_code("554 Transaction failed") == 554


@pytest.mark.asyncio
class TestEmailIdempotency:
    """Test email idempotency tracking prevents duplicates."""

    async def test_duplicate_send_prevented(self, async_db_session: AsyncSession):
        """Test that duplicate email send is prevented by idempotency tracking."""
        from infrastructure.adapters.database.email_delivery_tracking_repository import (
            EmailDeliveryTrackingRepository,
        )

        tracking_repo = EmailDeliveryTrackingRepository(async_db_session)

        event_id = str(uuid.uuid4())
        recipient = "test@example.com"
        template_key = "test.email"

        # First send - mark as delivered
        await tracking_repo.record_attempt(event_id, recipient, template_key)
        await tracking_repo.mark_delivered(event_id, recipient)
        await async_db_session.commit()

        # Check duplicate detection
        already_sent = await tracking_repo.is_already_sent(event_id, recipient)
        assert already_sent is True

    async def test_multiple_attempts_recorded(self, async_db_session: AsyncSession):
        """Test that multiple delivery attempts are recorded."""
        from infrastructure.adapters.database.email_delivery_tracking_repository import (
            EmailDeliveryTrackingRepository,
        )

        tracking_repo = EmailDeliveryTrackingRepository(async_db_session)

        event_id = str(uuid.uuid4())
        recipient = "test@example.com"
        template_key = "test.email"

        # Record multiple attempts
        await tracking_repo.record_attempt(event_id, recipient, template_key)
        await tracking_repo.record_attempt(event_id, recipient, template_key)
        await tracking_repo.record_attempt(event_id, recipient, template_key)
        await async_db_session.commit()

        # Verify attempt count
        tracking = await tracking_repo.get_tracking(event_id, recipient)
        assert tracking is not None
        assert tracking.attempt_count == 3

    async def test_transient_failure_tracking(self, async_db_session: AsyncSession):
        """Test that transient failures are tracked correctly."""
        from infrastructure.adapters.database.email_delivery_tracking_repository import (
            EmailDeliveryTrackingRepository,
        )

        tracking_repo = EmailDeliveryTrackingRepository(async_db_session)

        event_id = str(uuid.uuid4())
        recipient = "test@example.com"
        template_key = "test.email"

        # Record attempt and mark as transient failure
        await tracking_repo.record_attempt(event_id, recipient, template_key)
        await tracking_repo.mark_failed(
            event_id, recipient, "Connection timeout", is_permanent=False
        )
        await async_db_session.commit()

        # Verify status
        tracking = await tracking_repo.get_tracking(event_id, recipient)
        assert tracking is not None
        assert tracking.status == "failed_transient"
        assert "timeout" in tracking.last_error.lower()

    async def test_permanent_failure_tracking(self, async_db_session: AsyncSession):
        """Test that permanent failures are tracked correctly."""
        from infrastructure.adapters.database.email_delivery_tracking_repository import (
            EmailDeliveryTrackingRepository,
        )

        tracking_repo = EmailDeliveryTrackingRepository(async_db_session)

        event_id = str(uuid.uuid4())
        recipient = "invalid@example.com"
        template_key = "test.email"

        # Record attempt and mark as permanent failure
        await tracking_repo.record_attempt(event_id, recipient, template_key)
        await tracking_repo.mark_failed(
            event_id, recipient, "550 User not found", is_permanent=True
        )
        await async_db_session.commit()

        # Verify status
        tracking = await tracking_repo.get_tracking(event_id, recipient)
        assert tracking is not None
        assert tracking.status == "failed_permanent"
        assert "550" in tracking.last_error


@pytest.mark.asyncio
class TestEmailGatewayWithIdempotency:
    """Test email gateway with idempotency wrapper."""

    async def test_idempotency_skips_duplicate(
        self, async_db_session: AsyncSession, mock_template_repo, mock_config_repo
    ):
        """Test that idempotency wrapper skips duplicate sends."""
        from infrastructure.adapters.database.email_delivery_tracking_repository import (
            EmailDeliveryTrackingRepository,
        )

        tracking_repo = EmailDeliveryTrackingRepository(async_db_session)

        # Mock provider that should NOT be called on duplicate
        mock_provider = AsyncMock()
        mock_provider.send = AsyncMock(
            return_value={"success": True, "message_id": "test-123"}
        )

        # Create gateway with idempotency
        base_gateway = EmailGatewayImpl(
            template_repository=mock_template_repo,
            config_repository=mock_config_repo,
            provider_adapter=mock_provider,
        )

        gateway = EmailGatewayWithIdempotency(
            email_gateway=base_gateway,
            tracking_repository=tracking_repo,
        )

        event_id = str(uuid.uuid4())
        recipient = "test@example.com"

        # First send
        result1 = await gateway.send_email(
            recipient=recipient,
            template_key="test.email",
            payload={"variables": {"subject_var": "Test", "body_var": "Test"}},
            event_id=event_id,
        )
        await tracking_repo.mark_delivered(event_id, recipient)
        await async_db_session.commit()

        assert result1["success"] is True
        assert mock_provider.send.call_count == 1

        # Second send (duplicate) - should skip provider call
        result2 = await gateway.send_email(
            recipient=recipient,
            template_key="test.email",
            payload={"variables": {"subject_var": "Test", "body_var": "Test"}},
            event_id=event_id,
        )

        assert result2["success"] is True
        assert result2["metadata"]["duplicate_prevented"] is True
        # Provider should still only have been called once
        assert mock_provider.send.call_count == 1

    async def test_idempotency_tracks_permanent_failure(
        self, async_db_session: AsyncSession, mock_template_repo, mock_config_repo
    ):
        """Test that permanent failures are tracked correctly."""
        from infrastructure.adapters.database.email_delivery_tracking_repository import (
            EmailDeliveryTrackingRepository,
        )

        tracking_repo = EmailDeliveryTrackingRepository(async_db_session)

        # Mock provider that raises permanent error
        mock_provider = AsyncMock()
        mock_provider.send = AsyncMock(
            side_effect=EmailPermanentError("invalid@test.com", "550 User not found")
        )

        # Create gateway with idempotency
        base_gateway = EmailGatewayImpl(
            template_repository=mock_template_repo,
            config_repository=mock_config_repo,
            provider_adapter=mock_provider,
        )

        gateway = EmailGatewayWithIdempotency(
            email_gateway=base_gateway,
            tracking_repository=tracking_repo,
        )

        event_id = str(uuid.uuid4())
        recipient = "invalid@test.com"

        # Attempt send (should fail)
        with pytest.raises(EmailPermanentError):
            await gateway.send_email(
                recipient=recipient,
                template_key="test.email",
                payload={"variables": {"subject_var": "Test", "body_var": "Test"}},
                event_id=event_id,
            )

        await async_db_session.commit()

        # Verify permanent failure tracked
        tracking = await tracking_repo.get_tracking(event_id, recipient)
        assert tracking is not None
        assert tracking.status == "failed_permanent"


@pytest.mark.asyncio
class TestCorrelationTracking:
    """Test correlation ID tracking through email flow."""

    async def test_correlation_id_flows_through_gateway(
        self, mock_template_repo, mock_config_repo
    ):
        """Test that correlation ID is passed through entire email flow."""
        correlation_id = str(uuid.uuid4())

        # Mock provider to capture rendered email
        captured_email = {}

        async def capture_send(email):
            captured_email.update(email)
            return {"success": True, "message_id": "test-123"}

        mock_provider = AsyncMock()
        mock_provider.send = AsyncMock(side_effect=capture_send)

        # Create gateway
        gateway = EmailGatewayImpl(
            template_repository=mock_template_repo,
            config_repository=mock_config_repo,
            provider_adapter=mock_provider,
        )

        # Send email with correlation ID
        await gateway.send_email(
            recipient="test@example.com",
            template_key="test.email",
            payload={"variables": {"subject_var": "Test", "body_var": "Test"}},
            correlation_id=correlation_id,
        )

        # Verify correlation ID in rendered email
        assert captured_email.get("correlation_id") == correlation_id


@pytest.mark.asyncio
class TestEmailDeliveryStats:
    """Test email delivery statistics for monitoring."""

    async def test_delivery_stats_calculation(self, async_db_session: AsyncSession):
        """Test that delivery stats are calculated correctly."""
        from infrastructure.adapters.database.email_delivery_tracking_repository import (
            EmailDeliveryTrackingRepository,
        )

        tracking_repo = EmailDeliveryTrackingRepository(async_db_session)

        # Create mix of delivered, failed, and pending
        for i in range(10):
            event_id = str(uuid.uuid4())
            recipient = f"test{i}@example.com"
            await tracking_repo.record_attempt(event_id, recipient, "test.email")

            if i < 5:
                await tracking_repo.mark_delivered(event_id, recipient)
            elif i < 7:
                await tracking_repo.mark_failed(event_id, recipient, "Error", is_permanent=False)
            elif i < 9:
                await tracking_repo.mark_failed(event_id, recipient, "Error", is_permanent=True)
            # Last one remains pending

        await async_db_session.commit()

        # Get stats
        stats = await tracking_repo.get_delivery_stats()

        assert stats["delivered"] == 5
        assert stats["failed_transient"] == 2
        assert stats["failed_permanent"] == 2
        assert stats["pending"] == 1
        assert stats["total"] == 10

    async def test_failed_deliveries_query(self, async_db_session: AsyncSession):
        """Test querying failed deliveries for monitoring."""
        from infrastructure.adapters.database.email_delivery_tracking_repository import (
            EmailDeliveryTrackingRepository,
        )

        tracking_repo = EmailDeliveryTrackingRepository(async_db_session)

        # Create failed deliveries
        for i in range(5):
            event_id = str(uuid.uuid4())
            recipient = f"failed{i}@example.com"
            await tracking_repo.record_attempt(event_id, recipient, "test.email")
            await tracking_repo.mark_failed(
                event_id, recipient, f"Error {i}", is_permanent=(i < 2)
            )

        await async_db_session.commit()

        # Query all failures
        all_failed = await tracking_repo.get_failed_deliveries(limit=100)
        assert len(all_failed) == 5

        # Query permanent failures only
        permanent_failed = await tracking_repo.get_failed_deliveries(
            limit=100, permanent_only=True
        )
        assert len(permanent_failed) == 2
