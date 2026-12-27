"""
Handler for sending magic link emails.

Processes auth.magic_link_requested events by sending emails via email gateway.
"""

import logging
from typing import Any

from eventing import ConsumptionContext, EventEnvelope

logger = logging.getLogger(__name__)


class MagicLinkEmailHandler:
    """
    Handler for magic link email sending using email gateway.

    Responsibilities:
    - Receive MagicLinkRequested events
    - Extract email details from event payload
    - Send magic link email via DB-backed email gateway
    - Ensure idempotency (safe to retry)

    Architecture:
    - Uses EmailGateway interface (provider-agnostic)
    - Templates loaded from DB (configurable per client)
    - Delivery config loaded from DB (BCC, from, reply-to)
    """

    def __init__(
        self,
        session_factory: Any,
        email_gateway_factory: Any,
        default_client_id: str = "default",
    ) -> None:
        """
        Initialize handler with session factory and email gateway factory.

        Args:
            session_factory: Factory for creating database sessions
            email_gateway_factory: Factory for creating email gateway instances
            default_client_id: Default client ID if not in event payload
        """
        self._session_factory = session_factory
        self._email_gateway_factory = email_gateway_factory
        self._default_client_id = default_client_id

    async def handle(self, event: EventEnvelope, context: ConsumptionContext) -> None:
        """
        Handle magic link requested event.

        Args:
            event: Event envelope containing magic link request data
            context: Consumption context with retry information

        Raises:
            Exception: If email sending fails
        """
        payload = event.payload

        # Extract data from event payload
        email = payload.get("email")
        magic_link_url = payload.get("magic_link_url")
        expires_in_minutes = payload.get("expires_in_minutes", 15)
        user_id = payload.get("user_id")
        client_id = payload.get("client_id", self._default_client_id)

        if not email or not magic_link_url:
            logger.error(
                "Invalid magic link event payload: missing email or magic_link_url",
                extra={
                    "event_id": event.event_id,
                    "payload": payload,
                },
            )
            return

        logger.info(
            f"Sending magic link email to {email}",
            extra={
                "event_id": event.event_id,
                "email": email,
                "user_id": user_id,
                "client_id": client_id,
                "retry_count": context.retry_count,
                "correlation_id": context.correlation_id,
            },
        )

        # Create session for this event handling
        async with self._session_factory() as session:
            try:
                # Create email gateway with session-scoped repositories
                email_gateway = self._email_gateway_factory(session)

                # Send email via gateway with DB-backed template and idempotency tracking
                result = await email_gateway.send_email(
                    recipient=email,
                    template_key="auth.magic_link",
                    payload={
                        "variables": {
                            "magic_link_url": magic_link_url,
                            "expires_in_minutes": expires_in_minutes,
                            "email": email,
                        }
                    },
                    client_id=client_id,
                    correlation_id=context.correlation_id,
                    event_id=event.event_id,  # For idempotency tracking
                )

                logger.info(
                    f"Successfully sent magic link email to {email}",
                    extra={
                        "event_id": event.event_id,
                        "email": email,
                        "user_id": user_id,
                        "success": result.get("success"),
                        "message_id": result.get("message_id"),
                    },
                )

            except Exception as e:
                logger.error(
                    f"Failed to send magic link email to {email}: {e}",
                    extra={
                        "event_id": event.event_id,
                        "email": email,
                        "error": str(e),
                    },
                    exc_info=True,
                )
                raise
