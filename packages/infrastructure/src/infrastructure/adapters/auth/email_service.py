"""Legacy magic-link email adapters (prefer EmailGatewayImpl for production paths)."""

from __future__ import annotations

import logging

from infrastructure.adapters.email.smtp_provider import SMTPProviderAdapter

logger = logging.getLogger(__name__)


class ConsoleEmailService:
    """Console-based email service for local development."""

    async def send_magic_link(
        self,
        to_email: str,
        magic_link_url: str,
        expires_in_minutes: int,
    ) -> None:
        email_body = f"""
Full Stack Developer Platform - Login Link

Hello,

Click the link below to log in to your account:

{magic_link_url}

This link will expire in {expires_in_minutes} minutes.

If you did not request this login link, please ignore this email.

---
Full Stack Developer Platform
        """.strip()

        logger.info(
            "[DEV MODE] Magic link email to %s:\n%s\n%s\n%s",
            to_email,
            "=" * 60,
            email_body,
            "=" * 60,
        )


class SMTPEmailService:
    """SMTP magic-link delivery via the shared SMTPProviderAdapter gateway."""

    def __init__(
        self,
        smtp_host: str,
        smtp_port: int,
        smtp_username: str,
        smtp_password: str,
        from_email: str,
        *,
        use_tls: bool = True,
        timeout_seconds: int = 30,
    ) -> None:
        self._from_email = from_email
        self._provider = SMTPProviderAdapter(
            smtp_host=smtp_host,
            smtp_port=smtp_port,
            smtp_username=smtp_username,
            smtp_password=smtp_password,
            use_tls=use_tls,
            use_ssl=False,
            timeout_seconds=timeout_seconds,
        )

    async def send_magic_link(
        self,
        to_email: str,
        magic_link_url: str,
        expires_in_minutes: int,
    ) -> None:
        subject = "Sign in to Full Stack Developer Platform"
        body_text = (
            f"Click the link below to sign in. This link expires in {expires_in_minutes} minutes.\n\n"
            f"{magic_link_url}\n\n"
            "If you did not request this email, you can ignore it."
        )
        await self._provider.send(
            {
                "to": to_email,
                "from_email": self._from_email,
                "subject": subject,
                "body_text": body_text,
                "body_html": f"<p>{body_text.replace(chr(10), '<br/>')}</p>",
            },
        )
