"""Email template repository implementation."""

import logging
import uuid
from datetime import datetime

from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.models import EmailTemplate as EmailTemplateModel

logger = logging.getLogger(__name__)


class EmailTemplateRepository:
    """
    Repository for email template database operations.

    SQLAlchemy persistence for email templates (application/infrastructure contract).
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Initialize repository with database session.

        Args:
            session: SQLAlchemy async session
        """
        self._session = session

    async def get_by_key(
        self, client_id: str, template_key: str, active_only: bool = True
    ) -> EmailTemplateModel | None:
        """
        Fetch email template by client ID and template key.

        Args:
            client_id: Client/tenant identifier
            template_key: Template identifier (e.g., 'auth.magic_link')
            active_only: Only return active templates

        Returns:
            EmailTemplateModel if found, None otherwise
        """
        query = select(EmailTemplateModel).where(
            and_(
                EmailTemplateModel.client_id == client_id,
                EmailTemplateModel.template_key == template_key,
            )
        )

        if active_only:
            query = query.where(EmailTemplateModel.is_active.is_(True))

        # Get latest version
        query = query.order_by(desc(EmailTemplateModel.version))

        result = await self._session.execute(query)
        template = result.scalar_one_or_none()

        if template:
            logger.debug(
                f"Found email template: client_id={client_id}, "
                f"template_key={template_key}, version={template.version}"
            )
        else:
            logger.debug(
                f"Email template not found: client_id={client_id}, "
                f"template_key={template_key}"
            )

        return template

    async def get_latest_version(
        self, client_id: str, template_key: str
    ) -> EmailTemplateModel | None:
        """
        Get latest version of template for given client and key.

        Args:
            client_id: Client/tenant identifier
            template_key: Template identifier

        Returns:
            Latest active template version if found, None otherwise
        """
        return await self.get_by_key(client_id, template_key, active_only=True)

    async def create(self, template_data: dict) -> EmailTemplateModel:
        """
        Create a new email template.

        Args:
            template_data: Template data dict

        Returns:
            Created template with assigned ID
        """
        template = EmailTemplateModel(
            id=template_data.get("id", uuid.uuid4()),
            client_id=template_data["client_id"],
            template_key=template_data["template_key"],
            subject=template_data["subject"],
            body_html=template_data.get("body_html"),
            body_text=template_data.get("body_text"),
            variables_schema=template_data.get("variables_schema"),
            is_active=template_data.get("is_active", True),
            version=template_data.get("version", 1),
        )

        self._session.add(template)
        await self._session.flush()
        await self._session.refresh(template)

        logger.info(
            f"Created email template: id={template.id}, "
            f"client_id={template.client_id}, template_key={template.template_key}"
        )

        return template

    async def update(
        self, template_id: uuid.UUID, updates: dict
    ) -> EmailTemplateModel | None:
        """
        Update an existing email template.

        Args:
            template_id: Template UUID
            updates: Fields to update

        Returns:
            Updated template if found, None otherwise
        """
        query = select(EmailTemplateModel).where(EmailTemplateModel.id == template_id)
        result = await self._session.execute(query)
        template = result.scalar_one_or_none()

        if not template:
            logger.warning(f"Template not found for update: id={template_id}")
            return None

        for key, value in updates.items():
            if hasattr(template, key):
                setattr(template, key, value)

        template.updated_at = datetime.utcnow()
        await self._session.flush()
        await self._session.refresh(template)

        logger.info(f"Updated email template: id={template_id}")

        return template

    async def deactivate(self, template_id: uuid.UUID) -> bool:
        """
        Deactivate a template (soft delete).

        Args:
            template_id: Template UUID

        Returns:
            True if deactivated, False if not found
        """
        query = select(EmailTemplateModel).where(EmailTemplateModel.id == template_id)
        result = await self._session.execute(query)
        template = result.scalar_one_or_none()

        if not template:
            return False

        template.is_active = False
        template.updated_at = datetime.utcnow()
        await self._session.flush()

        logger.info(f"Deactivated email template: id={template_id}")

        return True

    async def list_by_client(
        self, client_id: str, active_only: bool = True
    ) -> list[EmailTemplateModel]:
        """
        List all templates for a client.

        Args:
            client_id: Client/tenant identifier
            active_only: Only return active templates

        Returns:
            List of templates
        """
        query = select(EmailTemplateModel).where(
            EmailTemplateModel.client_id == client_id
        )

        if active_only:
            query = query.where(EmailTemplateModel.is_active.is_(True))

        query = query.order_by(
            EmailTemplateModel.template_key, desc(EmailTemplateModel.version)
        )

        result = await self._session.execute(query)
        templates = result.scalars().all()

        return list(templates)
