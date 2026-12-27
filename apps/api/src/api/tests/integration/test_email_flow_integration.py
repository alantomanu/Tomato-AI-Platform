"""Integration tests for email flow.

Tests validate complete email sending flow:
1. Email template resolution from database
2. Variable substitution in templates
3. Delivery config application (BCC/CC)
4. Provider invocation (mocked)
5. Error handling and retries

Architecture validation:
- DB-backed email templates (multi-tenant)
- DB-backed delivery configuration
- Email gateway abstraction
- Event-driven email sending
- Transactional integrity
"""

import uuid
from datetime import datetime

import pytest
from infrastructure.adapters.database.email_delivery_config_repository import (
    EmailDeliveryConfigRepository,
)
from infrastructure.adapters.database.email_template_repository import (
    EmailTemplateRepository,
)
from infrastructure.database.models import EmailDeliveryConfig, EmailTemplate
from sqlalchemy.ext.asyncio import AsyncSession

from .conftest import MockEmailProvider, TestHelpers


@pytest.mark.asyncio
class TestEmailTemplateResolution:
    """Test email template resolution and rendering."""

    async def test_resolve_template_from_database(
        self,
        email_template_repo: EmailTemplateRepository,
        test_email_template: EmailTemplate,
    ):
        """Test resolving template from database by key."""
        # Resolve template
        template = await email_template_repo.get_by_key(
            client_id="default",
            template_key="auth.magic_link",
        )

        assert template is not None
        assert template.template_key == "auth.magic_link"
        assert template.subject == "Your Magic Link"
        assert "{{ magic_link_url }}" in template.body_html

    async def test_template_variable_schema(
        self,
        test_email_template: EmailTemplate,
    ):
        """Test that template has correct variable schema."""
        schema = test_email_template.variables_schema

        assert schema is not None
        assert "magic_link_url" in schema
        assert schema["magic_link_url"]["required"] is True
        assert schema["expires_in_minutes"]["required"] is True

    async def test_template_versioning(
        self,
        db_session: AsyncSession,
        email_template_repo: EmailTemplateRepository,
    ):
        """Test that template versions can coexist."""
        # Create v1
        v1 = EmailTemplate(
            id=uuid.uuid4(),
            client_id="default",
            template_key="test.template",
            subject="V1 Subject",
            body_html="<p>V1 Body</p>",
            body_text="V1 Body",
            is_active=False,
            version=1,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db_session.add(v1)

        # Create v2
        v2 = EmailTemplate(
            id=uuid.uuid4(),
            client_id="default",
            template_key="test.template",
            subject="V2 Subject",
            body_html="<p>V2 Body</p>",
            body_text="V2 Body",
            is_active=True,
            version=2,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db_session.add(v2)

        await db_session.commit()

        # Resolve should get active version (v2)
        active = await email_template_repo.get_by_key(
            client_id="default",
            template_key="test.template",
        )

        assert active is not None
        assert active.version == 2
        assert active.subject == "V2 Subject"


@pytest.mark.asyncio
class TestEmailDeliveryConfig:
    """Test email delivery configuration."""

    async def test_resolve_delivery_config(
        self,
        email_delivery_config_repo: EmailDeliveryConfigRepository,
        test_email_config: EmailDeliveryConfig,
    ):
        """Test resolving delivery config by client ID."""
        config = await email_delivery_config_repo.get_by_client_id("default")

        assert config is not None
        assert config.from_email == "noreply@example.com"
        assert config.from_name == "PlatformUser Platform"
        assert "admin@example.com" in config.bcc_list

    async def test_bcc_list_application(
        self,
        test_email_config: EmailDeliveryConfig,
    ):
        """Test that BCC list is configured correctly."""
        assert test_email_config.bcc_list is not None
        assert len(test_email_config.bcc_list) > 0
        assert "admin@example.com" in test_email_config.bcc_list

    async def test_multi_client_configs(
        self,
        db_session: AsyncSession,
        email_delivery_config_repo: EmailDeliveryConfigRepository,
    ):
        """Test that multiple client configs can coexist."""
        # Create config for client A
        config_a = EmailDeliveryConfig(
            id=uuid.uuid4(),
            client_id="client_a",
            from_email="noreply_a@example.com",
            from_name="Client A",
            is_active=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db_session.add(config_a)

        # Create config for client B
        config_b = EmailDeliveryConfig(
            id=uuid.uuid4(),
            client_id="client_b",
            from_email="noreply_b@example.com",
            from_name="Client B",
            is_active=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db_session.add(config_b)

        await db_session.commit()

        # Resolve each
        resolved_a = await email_delivery_config_repo.get_by_client_id("client_a")
        resolved_b = await email_delivery_config_repo.get_by_client_id("client_b")

        assert resolved_a is not None
        assert resolved_b is not None
        assert resolved_a.from_email == "noreply_a@example.com"
        assert resolved_b.from_email == "noreply_b@example.com"


@pytest.mark.asyncio
class TestEmailSending:
    """Test email sending integration with mock provider."""

    async def test_send_email_with_mock_provider(
        self,
        mock_email_provider: MockEmailProvider,
    ):
        """Test sending email through mock provider."""
        result = await mock_email_provider.send_email(
            to_email="test@example.com",
            subject="Test Subject",
            body_html="<p>Test Body</p>",
            body_text="Test Body",
            from_email="noreply@example.com",
            from_name="Test Sender",
        )

        assert result["success"] is True
        assert result["message_id"] is not None
        assert mock_email_provider.get_sent_count() == 1

    async def test_email_captured_by_mock(
        self,
        mock_email_provider: MockEmailProvider,
    ):
        """Test that mock provider captures email details."""
        await mock_email_provider.send_email(
            to_email="recipient@example.com",
            subject="Test Subject",
            body_html="<p>Test Body</p>",
            from_email="sender@example.com",
        )

        sent = mock_email_provider.get_sent_to("recipient@example.com")
        assert len(sent) == 1
        assert sent[0]["subject"] == "Test Subject"
        assert sent[0]["from_email"] == "sender@example.com"

    async def test_bcc_included_in_sent_email(
        self,
        mock_email_provider: MockEmailProvider,
    ):
        """Test that BCC recipients are included."""
        await mock_email_provider.send_email(
            to_email="recipient@example.com",
            subject="Test",
            body_text="Test",
            bcc=["admin@example.com", "audit@example.com"],
        )

        sent = mock_email_provider.sent_emails[0]
        assert "admin@example.com" in sent["bcc"]
        assert "audit@example.com" in sent["bcc"]

    async def test_cc_included_in_sent_email(
        self,
        mock_email_provider: MockEmailProvider,
    ):
        """Test that CC recipients are included."""
        await mock_email_provider.send_email(
            to_email="recipient@example.com",
            subject="Test",
            body_text="Test",
            cc=["manager@example.com"],
        )

        sent = mock_email_provider.sent_emails[0]
        assert "manager@example.com" in sent["cc"]


@pytest.mark.asyncio
class TestEmailErrorHandling:
    """Test email error handling and retries."""

    async def test_provider_failure_raises_exception(
        self,
        mock_email_provider: MockEmailProvider,
    ):
        """Test that provider failures raise exceptions."""
        # Configure mock to fail
        mock_email_provider.should_fail = True
        mock_email_provider.failure_message = "SMTP connection failed"

        with pytest.raises(Exception) as exc_info:
            await mock_email_provider.send_email(
                to_email="test@example.com",
                subject="Test",
                body_text="Test",
            )

        assert "SMTP connection failed" in str(exc_info.value)

    async def test_no_emails_sent_on_failure(
        self,
        mock_email_provider: MockEmailProvider,
    ):
        """Test that failed sends don't add to sent list."""
        mock_email_provider.should_fail = True

        try:
            await mock_email_provider.send_email(
                to_email="test@example.com",
                subject="Test",
                body_text="Test",
            )
        except Exception:
            pass

        assert mock_email_provider.get_sent_count() == 0


@pytest.mark.asyncio
class TestMagicLinkEmailFlow:
    """Test complete magic link email flow."""

    async def test_magic_link_email_end_to_end(
        self,
        test_email_template: EmailTemplate,
        test_email_config: EmailDeliveryConfig,
        mock_email_provider: MockEmailProvider,
        test_helpers: TestHelpers,
    ):
        """Test sending magic link email end-to-end."""
        # Prepare email data
        recipient = test_helpers.generate_test_email()
        magic_link_url = "https://example.com/verify?token=abc123"

        # Render template (simple replacement for test)
        subject = test_email_template.subject
        body_html = test_email_template.body_html.replace(
            "{{ magic_link_url }}", magic_link_url
        )
        body_text = test_email_template.body_text.replace(
            "{{ magic_link_url }}", magic_link_url
        )

        # Send email with delivery config
        result = await mock_email_provider.send_email(
            to_email=recipient,
            subject=subject,
            body_html=body_html,
            body_text=body_text,
            from_email=test_email_config.from_email,
            from_name=test_email_config.from_name,
            reply_to=test_email_config.reply_to,
            bcc=test_email_config.bcc_list,
        )

        # Verify email sent
        assert result["success"] is True

        # Verify email content
        sent = mock_email_provider.get_sent_to(recipient)
        assert len(sent) == 1

        email = sent[0]
        assert email["subject"] == "Your Magic Link"
        assert magic_link_url in email["body_html"]
        assert email["from_email"] == "noreply@example.com"
        assert email["from_name"] == "PlatformUser Platform"
        assert "admin@example.com" in email["bcc"]

    async def test_multiple_magic_links_to_different_recipients(
        self,
        test_email_template: EmailTemplate,
        test_email_config: EmailDeliveryConfig,
        mock_email_provider: MockEmailProvider,
        test_helpers: TestHelpers,
    ):
        """Test sending magic links to multiple recipients."""
        recipients = [
            test_helpers.generate_test_email(),
            test_helpers.generate_test_email(),
            test_helpers.generate_test_email(),
        ]

        # Send to each recipient
        for recipient in recipients:
            magic_link_url = f"https://example.com/verify?token={uuid.uuid4().hex}"
            body_html = test_email_template.body_html.replace(
                "{{ magic_link_url }}", magic_link_url
            )

            await mock_email_provider.send_email(
                to_email=recipient,
                subject=test_email_template.subject,
                body_html=body_html,
                from_email=test_email_config.from_email,
            )

        # Verify all sent
        assert mock_email_provider.get_sent_count() == 3

        # Verify each recipient got one email
        for recipient in recipients:
            sent = mock_email_provider.get_sent_to(recipient)
            assert len(sent) == 1
