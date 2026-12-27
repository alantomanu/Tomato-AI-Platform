"""Email gateway exceptions."""


class EmailGatewayError(Exception):
    """Base exception for email gateway errors."""

    pass


class TemplateNotFoundError(EmailGatewayError):
    """Raised when email template is not found."""

    def __init__(self, client_id: str, template_key: str) -> None:
        self.client_id = client_id
        self.template_key = template_key
        super().__init__(
            f"Email template not found: client_id={client_id}, template_key={template_key}"
        )


class ConfigNotFoundError(EmailGatewayError):
    """Raised when email delivery config is not found."""

    def __init__(self, client_id: str) -> None:
        self.client_id = client_id
        super().__init__(f"Email delivery config not found: client_id={client_id}")


class TemplateRenderError(EmailGatewayError):
    """Raised when template rendering fails."""

    def __init__(self, template_key: str, error: str) -> None:
        self.template_key = template_key
        self.error = error
        super().__init__(f"Template render failed for {template_key}: {error}")


class EmailDeliveryError(EmailGatewayError):
    """Raised when email delivery fails."""

    def __init__(self, recipient: str, error: str) -> None:
        self.recipient = recipient
        self.error = error
        super().__init__(f"Email delivery failed to {recipient}: {error}")


class EmailTransientError(EmailDeliveryError):
    """Raised when email delivery fails due to transient issue (should retry)."""

    pass


class EmailPermanentError(EmailDeliveryError):
    """Raised when email delivery fails due to permanent issue (should not retry)."""

    pass


class EmailTimeoutError(EmailTransientError):
    """Raised when email delivery times out."""

    pass


class EmailInvalidRecipientError(EmailPermanentError):
    """Raised when recipient email address is invalid."""

    pass


class EmailRateLimitError(EmailTransientError):
    """Raised when provider rate limit is exceeded."""

    pass
