"""Email gateway implementation with DB-backed templates and delivery config."""

import logging
from typing import Any

from infrastructure.adapters.email.exceptions import (
    ConfigNotFoundError,
    TemplateNotFoundError,
)
from infrastructure.adapters.email.renderer import JinjaTemplateRenderer

logger = logging.getLogger(__name__)


class EmailGatewayImpl:
    """
    Email gateway implementation.

    Responsibilities:
    - Fetch template by (client_id, template_key) from DB
    - Fetch delivery config by client_id from DB
    - Render template with payload variables
    - Compose RenderedEmail with all metadata
    - Delegate to provider adapter for sending

    Rules:
    - NO provider-specific logic (pure orchestration)
    - NO business logic (just template resolution and rendering)
    - Centralized template and config resolution
    """

    def __init__(
        self,
        template_repository: Any,
        config_repository: Any,
        provider_adapter: Any,
        renderer: JinjaTemplateRenderer | None = None,
        *,
        runtime_from_email: str | None = None,
        runtime_from_name: str | None = None,
    ) -> None:
        """
        Initialize email gateway.

        Args:
            template_repository: Repository for fetching email templates
            config_repository: Repository for fetching delivery configs
            provider_adapter: Email provider adapter for sending
            renderer: Template renderer (defaults to JinjaTemplateRenderer)
            runtime_from_email: When set (e.g. from ``EMAIL_FROM_EMAIL``), overrides DB ``from_email``
            runtime_from_name: When set (e.g. from ``EMAIL_FROM_NAME``), overrides DB ``from_name``
        """
        self._template_repo = template_repository
        self._config_repo = config_repository
        self._provider = provider_adapter
        self._renderer = renderer or JinjaTemplateRenderer()
        self._runtime_from_email = (
            runtime_from_email.strip() if runtime_from_email and runtime_from_email.strip() else None
        )
        self._runtime_from_name = (
            runtime_from_name.strip() if runtime_from_name and runtime_from_name.strip() else None
        )

    async def send_email(
        self,
        recipient: str,
        template_key: str,
        payload: dict[str, Any],
        client_id: str = "default",
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Send email using DB-backed template and delivery config.

        Flow:
        1. Fetch template by (client_id, template_key)
        2. If not found, fallback to client_id='default'
        3. Fetch delivery config by client_id
        4. If not found, fallback to client_id='default'
        5. Render template with payload variables
        6. Compose RenderedEmail with delivery config
        7. Send via provider adapter

        Args:
            recipient: Recipient email address
            template_key: Template identifier (e.g., 'auth.magic_link')
            payload: Dict with 'variables' key containing template variables
            client_id: Client/tenant identifier (default: 'default')
            correlation_id: Optional correlation ID for tracing (default: generated)

        Returns:
            EmailResult dict with send status

        Raises:
            TemplateNotFoundError: If template not found (including fallback)
            ConfigNotFoundError: If delivery config not found (including fallback)
            TemplateRenderError: If template rendering fails
            EmailDeliveryError: If email sending fails
        """
        # Generate correlation ID if not provided
        if correlation_id is None:
            import uuid
            correlation_id = str(uuid.uuid4())

        logger.info(
            f"Sending email: recipient={recipient}, template_key={template_key}, "
            f"client_id={client_id}, correlation_id={correlation_id}"
        )

        # Step 1: Fetch template
        template = await self._fetch_template(client_id, template_key)

        # Step 2: Fetch delivery config
        config = await self._fetch_config(client_id)

        # Step 3: Render template
        variables = payload.get("variables", {})
        rendered_subject, rendered_body_html, rendered_body_text = await self._renderer.render(
            template_key=template_key,
            subject=template.subject,
            body_html=template.body_html,
            body_text=template.body_text,
            variables=variables,
        )

        from_email = self._runtime_from_email or config.from_email
        from_name = self._runtime_from_name or config.from_name

        # Step 4: Compose RenderedEmail with correlation tracking
        rendered_email = {
            "to": recipient,
            "subject": rendered_subject,
            "body_html": rendered_body_html,
            "body_text": rendered_body_text,
            "from_email": from_email,
            "from_name": from_name,
            "reply_to": config.reply_to,
            "bcc": config.bcc_list or [],
            "cc": config.cc_list or [],
            "template_key": template_key,
            "template_version": template.version,
            "client_id": client_id,
            "correlation_id": correlation_id,
        }

        logger.info(
            f"Composed email: recipient={recipient}, subject={rendered_subject[:50]}..., "
            f"from={from_email}, template_version={template.version}, "
            f"correlation_id={correlation_id}"
        )

        # Step 5: Send via provider adapter
        try:
            result = await self._provider.send(rendered_email)

            logger.info(
                f"Email sent successfully: recipient={recipient}, "
                f"message_id={result.get('message_id')}, correlation_id={correlation_id}"
            )

            return result

        except Exception as e:
            logger.error(
                f"Email sending failed: recipient={recipient}, error={str(e)}, "
                f"correlation_id={correlation_id}",
                exc_info=True,
            )
            raise

    async def _fetch_template(self, client_id: str, template_key: str) -> Any:
        """
        Fetch template with fallback to default client.

        Args:
            client_id: Client identifier
            template_key: Template key

        Returns:
            Template model

        Raises:
            TemplateNotFoundError: If template not found (including fallback)
        """
        # Try client-specific template first
        template = await self._template_repo.get_by_key(client_id, template_key)

        if template:
            logger.debug(
                f"Found client-specific template: client_id={client_id}, "
                f"template_key={template_key}, version={template.version}"
            )
            return template

        # Fallback to default template
        if client_id != "default":
            logger.debug(
                f"Client-specific template not found, trying fallback: "
                f"client_id=default, template_key={template_key}"
            )
            template = await self._template_repo.get_by_key("default", template_key)

            if template:
                logger.info(
                    f"Using default template as fallback: template_key={template_key}, "
                    f"version={template.version}"
                )
                return template

        # No template found
        logger.error(
            f"Template not found (including fallback): client_id={client_id}, "
            f"template_key={template_key}"
        )
        raise TemplateNotFoundError(client_id, template_key)

    async def _fetch_config(self, client_id: str) -> Any:
        """
        Fetch delivery config with fallback to default client.

        Args:
            client_id: Client identifier

        Returns:
            Delivery config model

        Raises:
            ConfigNotFoundError: If config not found (including fallback)
        """
        # Try client-specific config first
        config = await self._config_repo.get_by_client_id(client_id)

        if config:
            logger.debug(
                f"Found client-specific config: client_id={client_id}, "
                f"from_email={config.from_email}"
            )
            return config

        # Fallback to default config
        if client_id != "default":
            logger.debug(
                "Client-specific config not found, trying fallback: client_id=default"
            )
            config = await self._config_repo.get_by_client_id("default")

            if config:
                logger.info(
                    f"Using default config as fallback: from_email={config.from_email}"
                )
                return config

        # No config found
        logger.error(
            f"Delivery config not found (including fallback): client_id={client_id}"
        )
        raise ConfigNotFoundError(client_id)
