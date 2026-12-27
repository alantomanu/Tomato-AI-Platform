"""Template renderer implementation using Jinja2."""

import logging
from typing import Any

from jinja2 import Environment, StrictUndefined
from jinja2.exceptions import TemplateError, UndefinedError

from infrastructure.adapters.email.exceptions import TemplateRenderError

logger = logging.getLogger(__name__)


class JinjaTemplateRenderer:
    """
    Safe template renderer using Jinja2.

    Features:
    - Variable substitution with automatic escaping
    - Strict undefined variable handling (fail-fast)
    - HTML autoescape for injection prevention
    """

    def __init__(self) -> None:
        """Initialize Jinja2 environment with safe defaults."""
        self._env = Environment(
            autoescape=True,  # Prevent XSS injection
            undefined=StrictUndefined,  # Fail on undefined variables
        )

    async def render(
        self, template_key: str, subject: str, body_html: str | None, body_text: str | None, variables: dict[str, Any]
    ) -> tuple[str, str | None, str | None]:
        """
        Render email template with payload variables.

        Args:
            template_key: Template identifier (for error reporting)
            subject: Subject template string
            body_html: HTML body template string
            body_text: Plain text body template string
            variables: Variables for template rendering

        Returns:
            Tuple of (rendered_subject, rendered_body_html, rendered_body_text)

        Raises:
            TemplateRenderError: If rendering fails
        """
        try:
            # Render subject
            subject_template = self._env.from_string(subject)
            rendered_subject = subject_template.render(**variables)

            # Render HTML body (if present)
            rendered_body_html = None
            if body_html:
                html_template = self._env.from_string(body_html)
                rendered_body_html = html_template.render(**variables)

            # Render text body (if present)
            rendered_body_text = None
            if body_text:
                text_template = self._env.from_string(body_text)
                rendered_body_text = text_template.render(**variables)

            logger.debug(
                f"Successfully rendered template: {template_key}",
                extra={
                    "template_key": template_key,
                    "variables": list(variables.keys()),
                },
            )

            return rendered_subject, rendered_body_html, rendered_body_text

        except UndefinedError as e:
            error_msg = f"Undefined variable in template: {str(e)}"
            logger.error(
                f"Template rendering failed: {error_msg}",
                extra={
                    "template_key": template_key,
                    "error": str(e),
                    "variables_provided": list(variables.keys()),
                },
                exc_info=True,
            )
            raise TemplateRenderError(template_key, error_msg) from e

        except TemplateError as e:
            error_msg = f"Template syntax error: {str(e)}"
            logger.error(
                f"Template rendering failed: {error_msg}",
                extra={
                    "template_key": template_key,
                    "error": str(e),
                },
                exc_info=True,
            )
            raise TemplateRenderError(template_key, error_msg) from e

        except Exception as e:
            error_msg = f"Unexpected rendering error: {str(e)}"
            logger.error(
                f"Template rendering failed: {error_msg}",
                extra={
                    "template_key": template_key,
                    "error": str(e),
                },
                exc_info=True,
            )
            raise TemplateRenderError(template_key, error_msg) from e
