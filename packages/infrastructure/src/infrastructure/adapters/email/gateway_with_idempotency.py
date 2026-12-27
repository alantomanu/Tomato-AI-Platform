"""Email gateway with idempotency tracking integration.

This wrapper adds idempotency protection to the base email gateway,
preventing duplicate email sends under retry and worker restart scenarios.
"""

import logging
from typing import Any

from infrastructure.adapters.email.exceptions import (
    EmailPermanentError,
    EmailTransientError,
)
from infrastructure.adapters.email.gateway import EmailGatewayImpl

logger = logging.getLogger(__name__)


class EmailGatewayWithIdempotency:
    """
    Email gateway wrapper that adds idempotency tracking.

    Responsibilities:
    - Check if email already sent for event_id + recipient
    - Track delivery attempts to prevent duplicates
    - Delegate actual sending to base EmailGatewayImpl
    - Update tracking status based on delivery result

    Architecture:
    - Wraps EmailGatewayImpl (decorator pattern)
    - Uses EmailDeliveryTrackingRepository for idempotency
    - Maintains clean separation: gateway logic + tracking logic
    """

    def __init__(
        self,
        email_gateway: EmailGatewayImpl,
        tracking_repository: Any,
    ) -> None:
        """
        Initialize gateway with idempotency tracking.

        Args:
            email_gateway: Base email gateway implementation
            tracking_repository: Email delivery tracking repository
        """
        self._gateway = email_gateway
        self._tracking_repo = tracking_repository

    async def send_email(
        self,
        recipient: str,
        template_key: str,
        payload: dict[str, Any],
        client_id: str = "default",
        correlation_id: str | None = None,
        event_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Send email with idempotency protection.

        If event_id is provided, checks if email already sent for
        this event_id + recipient combination. If already sent,
        returns success without re-sending.

        Args:
            recipient: Recipient email address
            template_key: Template identifier
            payload: Template variables
            client_id: Client/tenant identifier
            correlation_id: Optional correlation ID for tracing
            event_id: Optional event ID for idempotency tracking

        Returns:
            EmailResult dict with send status

        Raises:
            Same exceptions as EmailGatewayImpl.send_email
        """
        # If no event_id provided, delegate directly (no idempotency tracking)
        if event_id is None:
            logger.debug(
                f"No event_id provided, skipping idempotency check: recipient={recipient}"
            )
            return await self._gateway.send_email(
                recipient=recipient,
                template_key=template_key,
                payload=payload,
                client_id=client_id,
                correlation_id=correlation_id,
            )

        # Check if already sent
        already_sent = await self._tracking_repo.is_already_sent(event_id, recipient)
        if already_sent:
            logger.info(
                f"Email already sent, skipping duplicate: event_id={event_id}, "
                f"recipient={recipient}, correlation_id={correlation_id}"
            )
            return {
                "success": True,
                "message_id": None,
                "error": None,
                "metadata": {
                    "duplicate_prevented": True,
                    "event_id": event_id,
                    "correlation_id": correlation_id,
                },
            }

        # Record attempt
        await self._tracking_repo.record_attempt(
            event_id=event_id,
            recipient=recipient,
            template_key=template_key,
            correlation_id=correlation_id,
        )

        logger.info(
            f"Sending email with idempotency tracking: event_id={event_id}, "
            f"recipient={recipient}, correlation_id={correlation_id}"
        )

        try:
            # Delegate to base gateway
            result = await self._gateway.send_email(
                recipient=recipient,
                template_key=template_key,
                payload=payload,
                client_id=client_id,
                correlation_id=correlation_id,
            )

            # Mark as delivered
            await self._tracking_repo.mark_delivered(
                event_id=event_id,
                recipient=recipient,
                provider_message_id=result.get("message_id"),
            )

            logger.info(
                f"Email delivery tracked successfully: event_id={event_id}, "
                f"recipient={recipient}, correlation_id={correlation_id}"
            )

            return result

        except EmailPermanentError as e:
            # Permanent failure - mark and don't retry
            await self._tracking_repo.mark_failed(
                event_id=event_id,
                recipient=recipient,
                error=str(e),
                is_permanent=True,
            )
            logger.error(
                f"Permanent email failure tracked: event_id={event_id}, "
                f"recipient={recipient}, error={str(e)}"
            )
            raise

        except EmailTransientError as e:
            # Transient failure - mark but allow retry
            await self._tracking_repo.mark_failed(
                event_id=event_id,
                recipient=recipient,
                error=str(e),
                is_permanent=False,
            )
            logger.warning(
                f"Transient email failure tracked: event_id={event_id}, "
                f"recipient={recipient}, error={str(e)}"
            )
            raise

        except Exception as e:
            # Unknown failure - mark as transient for safety
            await self._tracking_repo.mark_failed(
                event_id=event_id,
                recipient=recipient,
                error=str(e),
                is_permanent=False,
            )
            logger.error(
                f"Unknown email failure tracked: event_id={event_id}, "
                f"recipient={recipient}, error={str(e)}",
                exc_info=True,
            )
            raise
