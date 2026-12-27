"""Email delivery configuration repository implementation."""

import logging
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.models import EmailDeliveryConfig as EmailDeliveryConfigModel

logger = logging.getLogger(__name__)


class EmailDeliveryConfigRepository:
    """
    Repository for email delivery configuration database operations.

    SQLAlchemy persistence for email delivery configuration (application/infrastructure contract).
    """

    def __init__(self, session: AsyncSession) -> None:
        """
        Initialize repository with database session.

        Args:
            session: SQLAlchemy async session
        """
        self._session = session

    async def get_by_client_id(
        self, client_id: str, active_only: bool = True
    ) -> EmailDeliveryConfigModel | None:
        """
        Fetch delivery config for a client.

        Args:
            client_id: Client/tenant identifier
            active_only: Only return active configs

        Returns:
            EmailDeliveryConfigModel if found, None otherwise
        """
        query = select(EmailDeliveryConfigModel).where(
            EmailDeliveryConfigModel.client_id == client_id
        )

        if active_only:
            query = query.where(EmailDeliveryConfigModel.is_active.is_(True))

        result = await self._session.execute(query)
        config = result.scalar_one_or_none()

        if config:
            logger.debug(
                f"Found email delivery config: client_id={client_id}, "
                f"from_email={config.from_email}"
            )
        else:
            logger.debug(f"Email delivery config not found: client_id={client_id}")

        return config

    async def create(self, config_data: dict) -> EmailDeliveryConfigModel:
        """
        Create email delivery configuration.

        Args:
            config_data: Configuration data dict

        Returns:
            Created config with assigned ID
        """
        config = EmailDeliveryConfigModel(
            id=config_data.get("id", uuid.uuid4()),
            client_id=config_data["client_id"],
            from_email=config_data["from_email"],
            from_name=config_data.get("from_name"),
            reply_to=config_data.get("reply_to"),
            bcc_list=config_data.get("bcc_list"),
            cc_list=config_data.get("cc_list"),
            provider_config_ref=config_data.get("provider_config_ref"),
            is_active=config_data.get("is_active", True),
        )

        self._session.add(config)
        await self._session.flush()
        await self._session.refresh(config)

        logger.info(
            f"Created email delivery config: id={config.id}, "
            f"client_id={config.client_id}"
        )

        return config

    async def update(
        self, config_id: uuid.UUID, updates: dict
    ) -> EmailDeliveryConfigModel | None:
        """
        Update an existing email delivery config.

        Args:
            config_id: Config UUID
            updates: Fields to update

        Returns:
            Updated config if found, None otherwise
        """
        query = select(EmailDeliveryConfigModel).where(
            EmailDeliveryConfigModel.id == config_id
        )
        result = await self._session.execute(query)
        config = result.scalar_one_or_none()

        if not config:
            logger.warning(f"Config not found for update: id={config_id}")
            return None

        for key, value in updates.items():
            if hasattr(config, key):
                setattr(config, key, value)

        config.updated_at = datetime.utcnow()
        await self._session.flush()
        await self._session.refresh(config)

        logger.info(f"Updated email delivery config: id={config_id}")

        return config

    async def deactivate(self, config_id: uuid.UUID) -> bool:
        """
        Deactivate a config (soft delete).

        Args:
            config_id: Config UUID

        Returns:
            True if deactivated, False if not found
        """
        query = select(EmailDeliveryConfigModel).where(
            EmailDeliveryConfigModel.id == config_id
        )
        result = await self._session.execute(query)
        config = result.scalar_one_or_none()

        if not config:
            return False

        config.is_active = False
        config.updated_at = datetime.utcnow()
        await self._session.flush()

        logger.info(f"Deactivated email delivery config: id={config_id}")

        return True

    async def list_all(self, active_only: bool = True) -> list[EmailDeliveryConfigModel]:
        """
        List all delivery configs.

        Args:
            active_only: Only return active configs

        Returns:
            List of configs
        """
        query = select(EmailDeliveryConfigModel)

        if active_only:
            query = query.where(EmailDeliveryConfigModel.is_active.is_(True))

        query = query.order_by(EmailDeliveryConfigModel.client_id)

        result = await self._session.execute(query)
        configs = result.scalars().all()

        return list(configs)
