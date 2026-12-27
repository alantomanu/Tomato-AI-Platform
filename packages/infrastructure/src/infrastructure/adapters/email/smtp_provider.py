"""SMTP email provider adapter implementation."""

import asyncio
import logging
import smtplib
import socket
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

from infrastructure.adapters.email.exceptions import (
    EmailDeliveryError,
    EmailPermanentError,
    EmailTimeoutError,
    EmailTransientError,
)

logger = logging.getLogger(__name__)


def normalize_recipient_list(value: Any) -> list[str]:
    """Coerce cc/bcc from delivery config (None, str, or list) into a join-safe list."""
    if value is None:
        return []
    if isinstance(value, str):
        stripped = value.strip()
        return [stripped] if stripped else []
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if item and str(item).strip()]
    return []


def format_recipient_list_for_log(value: Any) -> str:
    recipients = normalize_recipient_list(value)
    return ", ".join(recipients) if recipients else "N/A"


class SMTPProviderAdapter:
    """
    SMTP email provider adapter with reliability enhancements.

    Responsibilities:
    - Send rendered email via SMTP
    - Apply delivery config (BCC, CC, from/reply-to)
    - Handle SMTP-specific API calls
    - Classify errors as transient or permanent
    - Apply timeout protection
    - Log delivery attempts with correlation tracking

    This adapter is provider-specific and replaceable.
    """

    # SMTP error code classification
    TRANSIENT_SMTP_CODES = {
        421,  # Service not available, try again later
        450,  # Requested mail action not taken: mailbox unavailable (e.g., mailbox busy)
        451,  # Requested action aborted: local error in processing
        452,  # Requested action not taken: insufficient system storage
        454,  # Temporary authentication failure
    }

    PERMANENT_SMTP_CODES = {
        500,  # Syntax error, command unrecognized
        501,  # Syntax error in parameters or arguments
        502,  # Command not implemented
        503,  # Bad sequence of commands
        504,  # Command parameter not implemented
        521,  # Domain does not accept mail
        530,  # Authentication required
        535,  # Authentication credentials invalid
        550,  # Requested action not taken: mailbox unavailable (e.g., mailbox not found, no access)
        551,  # User not local; please try <forward-path>
        552,  # Requested mail action aborted: exceeded storage allocation
        553,  # Requested action not taken: mailbox name not allowed
        554,  # Transaction failed
    }

    def __init__(
        self,
        smtp_host: str,
        smtp_port: int,
        smtp_username: str | None = None,
        smtp_password: str | None = None,
        use_tls: bool = True,
        use_ssl: bool = False,
        timeout_seconds: float = 30.0,
        connection_timeout_seconds: float = 10.0,
    ) -> None:
        """
        Initialize SMTP provider adapter.

        Args:
            smtp_host: SMTP server host
            smtp_port: SMTP server port
            smtp_username: SMTP username (optional for unauthenticated)
            smtp_password: SMTP password (optional for unauthenticated)
            use_tls: Use STARTTLS (default: True)
            use_ssl: Use SSL/TLS from start (default: False)
            timeout_seconds: Overall operation timeout (default: 30 seconds)
            connection_timeout_seconds: Connection timeout (default: 10 seconds)
        """
        self._smtp_host = smtp_host
        self._smtp_port = smtp_port
        self._smtp_username = smtp_username
        self._smtp_password = smtp_password
        self._use_tls = use_tls
        self._use_ssl = use_ssl
        self._timeout_seconds = timeout_seconds
        self._connection_timeout_seconds = connection_timeout_seconds

        logger.info(
            f"Initialized SMTP provider: host={smtp_host}, port={smtp_port}, "
            f"tls={use_tls}, ssl={use_ssl}, timeout={timeout_seconds}s"
        )

    async def send(self, email: dict[str, Any]) -> dict[str, Any]:
        """
        Send a fully rendered email via SMTP with timeout and error classification.

        Args:
            email: Rendered email dict with all fields

        Returns:
            EmailResult dict with send status

        Raises:
            EmailTimeoutError: If operation times out
            EmailTransientError: If transient failure occurs (should retry)
            EmailPermanentError: If permanent failure occurs (should not retry)
            EmailDeliveryError: If delivery fails with unknown error type
        """
        recipient = email["to"]
        subject = email["subject"]
        from_email = email["from_email"]
        correlation_id = email.get("correlation_id", "unknown")

        logger.info(
            f"Sending email via SMTP: to={recipient}, subject={subject[:50]}..., "
            f"from={from_email}, correlation_id={correlation_id}"
        )

        try:
            cc_list = normalize_recipient_list(email.get("cc"))
            bcc_list = normalize_recipient_list(email.get("bcc"))

            # Compose MIME message
            msg = self._compose_message(email, cc_list=cc_list)

            # Send via SMTP with timeout protection
            await asyncio.wait_for(
                asyncio.to_thread(
                    self._send_smtp,
                    msg,
                    from_email,
                    recipient,
                    bcc_list,
                    cc_list,
                ),
                timeout=self._timeout_seconds,
            )

            logger.info(
                f"Successfully sent email via SMTP: to={recipient}, correlation_id={correlation_id}"
            )

            return {
                "success": True,
                "message_id": None,  # SMTP doesn't provide message ID by default
                "error": None,
                "metadata": {
                    "provider": "smtp",
                    "host": self._smtp_host,
                    "correlation_id": correlation_id,
                },
            }

        except TimeoutError as e:
            error_msg = f"SMTP operation timeout after {self._timeout_seconds}s"
            logger.error(
                f"Email delivery timed out: {error_msg}",
                extra={
                    "recipient": recipient,
                    "correlation_id": correlation_id,
                    "timeout_seconds": self._timeout_seconds,
                },
                exc_info=True,
            )
            raise EmailTimeoutError(recipient, error_msg) from e

        # SMTPException subclasses OSError in Python 3; handle SMTP before generic OSError
        # or SMTPDataError (e.g. 550) is misclassified as a transient network failure.
        except smtplib.SMTPException as e:
            # Classify SMTP error as transient or permanent
            error_msg = str(e)
            error_code = self._extract_smtp_error_code(error_msg)

            if error_code in self.PERMANENT_SMTP_CODES:
                logger.error(
                    f"Permanent email delivery failure: {error_msg}",
                    extra={
                        "recipient": recipient,
                        "correlation_id": correlation_id,
                        "smtp_code": error_code,
                        "error_type": "permanent",
                    },
                    exc_info=True,
                )
                raise EmailPermanentError(recipient, error_msg) from e
            elif error_code in self.TRANSIENT_SMTP_CODES:
                logger.warning(
                    f"Transient email delivery failure: {error_msg}",
                    extra={
                        "recipient": recipient,
                        "correlation_id": correlation_id,
                        "smtp_code": error_code,
                        "error_type": "transient",
                    },
                    exc_info=True,
                )
                raise EmailTransientError(recipient, error_msg) from e
            else:
                # Unknown SMTP error - treat as transient for safety
                logger.warning(
                    f"Unknown SMTP error (treating as transient): {error_msg}",
                    extra={
                        "recipient": recipient,
                        "correlation_id": correlation_id,
                        "smtp_code": error_code,
                        "error_type": "unknown",
                    },
                    exc_info=True,
                )
                raise EmailTransientError(recipient, error_msg) from e

        except (TimeoutError, socket.gaierror, OSError, ConnectionError) as e:
            error_msg = f"Network or connection error: {str(e)}"
            logger.error(
                f"Transient email delivery failure: {error_msg}",
                extra={
                    "recipient": recipient,
                    "correlation_id": correlation_id,
                    "error_type": type(e).__name__,
                },
                exc_info=True,
            )
            raise EmailTransientError(recipient, error_msg) from e

        except Exception as e:
            error_msg = f"Unexpected email delivery error: {str(e)}"
            logger.error(
                f"Unexpected email delivery failure: {error_msg}",
                extra={
                    "recipient": recipient,
                    "correlation_id": correlation_id,
                    "error_type": type(e).__name__,
                },
                exc_info=True,
            )
            raise EmailDeliveryError(recipient, error_msg) from e

    def _compose_message(
        self,
        email: dict[str, Any],
        *,
        cc_list: list[str] | None = None,
    ) -> MIMEMultipart:
        """
        Compose MIME message from rendered email.

        Args:
            email: Rendered email dict

        Returns:
            MIME message ready for sending
        """
        msg = MIMEMultipart("alternative")

        # Headers
        msg["Subject"] = email["subject"]
        msg["From"] = self._format_email_address(email["from_email"], email.get("from_name"))
        msg["To"] = email["to"]

        if email.get("reply_to"):
            msg["Reply-To"] = email["reply_to"]

        cc = cc_list if cc_list is not None else normalize_recipient_list(email.get("cc"))
        if cc:
            msg["Cc"] = ", ".join(cc)

        # Note: BCC is handled separately in _send_smtp (not in headers)

        # Body parts (text first, then HTML as per RFC 2046)
        if email.get("body_text"):
            text_part = MIMEText(email["body_text"], "plain", "utf-8")
            msg.attach(text_part)

        if email.get("body_html"):
            html_part = MIMEText(email["body_html"], "html", "utf-8")
            msg.attach(html_part)

        return msg

    def _send_smtp(
        self,
        msg: MIMEMultipart,
        from_email: str,
        to_email: str,
        bcc_list: list[str] | None,
        cc_list: list[str] | None,
    ) -> None:
        """
        Send message via SMTP server with timeout protection.

        Args:
            msg: MIME message to send
            from_email: Sender email
            to_email: Recipient email
            bcc_list: BCC recipients
            cc_list: CC recipients

        Raises:
            smtplib.SMTPException: If SMTP operation fails
            socket.timeout: If connection times out
        """
        # Collect all recipients (to, cc, bcc)
        recipients = [to_email]
        if cc_list:
            recipients.extend(cc_list)
        if bcc_list:
            recipients.extend(bcc_list)

        # Connect and send with timeout
        if self._use_ssl:
            # Use SMTP_SSL for implicit SSL/TLS
            with smtplib.SMTP_SSL(
                self._smtp_host,
                self._smtp_port,
                timeout=self._connection_timeout_seconds,
            ) as server:
                self._authenticate_and_send(server, from_email, recipients, msg)
        else:
            # Use SMTP with optional STARTTLS
            with smtplib.SMTP(
                self._smtp_host,
                self._smtp_port,
                timeout=self._connection_timeout_seconds,
            ) as server:
                if self._use_tls:
                    server.starttls()
                self._authenticate_and_send(server, from_email, recipients, msg)

    def _authenticate_and_send(
        self,
        server: smtplib.SMTP | smtplib.SMTP_SSL,
        from_email: str,
        recipients: list[str],
        msg: MIMEMultipart,
    ) -> None:
        """
        Authenticate with SMTP server and send message.

        Args:
            server: SMTP server connection
            from_email: Sender email
            recipients: All recipients (to, cc, bcc)
            msg: MIME message to send
        """
        # Authenticate if credentials provided
        if self._smtp_username and self._smtp_password:
            server.login(self._smtp_username, self._smtp_password)
            logger.debug("Authenticated with SMTP server")

        # Send message
        server.sendmail(from_email, recipients, msg.as_string())
        logger.debug(f"Sent message to {len(recipients)} recipient(s)")

    @staticmethod
    def _format_email_address(email: str, name: str | None) -> str:
        """
        Format email address with optional display name.

        Args:
            email: Email address
            name: Display name (optional)

        Returns:
            Formatted email address (e.g., "John Doe <john@example.com>")
        """
        if name:
            return f"{name} <{email}>"
        return email

    @staticmethod
    def _extract_smtp_error_code(error_message: str) -> int | None:
        """
        Extract SMTP error code from error message.

        Args:
            error_message: SMTP error message

        Returns:
            SMTP error code (e.g., 550) or None if not found
        """
        import re

        # SMTP error messages typically start with error code
        # Examples:
        #   "550 5.1.1 User unknown"
        #   "(550, b'5.1.1 User unknown')"
        match = re.search(r"\b([45]\d{2})\b", error_message)
        if match:
            return int(match.group(1))
        return None


class ConsoleEmailProviderAdapter:
    """
    Console-based email provider for development/testing.

    Logs emails to console instead of sending them.
    Useful for local development and testing.
    """

    async def send(self, email: dict[str, Any]) -> dict[str, Any]:
        """
        Log email to console (development mode).

        Args:
            email: Rendered email dict

        Returns:
            EmailResult dict (always successful)
        """
        recipient = email["to"]
        subject = email["subject"]
        from_email = email["from_email"]
        correlation_id = email.get("correlation_id", "N/A")

        email_body = f"""
{'=' * 70}
EMAIL (CONSOLE MODE - NOT SENT)
{'=' * 70}
To: {recipient}
From: {from_email} ({email.get('from_name', 'N/A')})
Reply-To: {email.get('reply_to', 'N/A')}
CC: {format_recipient_list_for_log(email.get('cc'))}
BCC: {format_recipient_list_for_log(email.get('bcc'))}
Subject: {subject}

Template: {email.get('template_key', 'N/A')} (v{email.get('template_version', 'N/A')})
Client ID: {email.get('client_id', 'N/A')}
Correlation ID: {correlation_id}

--- TEXT BODY ---
{email.get('body_text', '(none)')}

--- HTML BODY ---
{email.get('body_html', '(none)')}
{'=' * 70}
        """.strip()

        logger.info(f"\n{email_body}\n")

        return {
            "success": True,
            "message_id": "console-mode-no-id",
            "error": None,
            "metadata": {
                "provider": "console",
                "mode": "development",
                "correlation_id": correlation_id,
            },
        }
