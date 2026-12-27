"""
Factory for creating infrastructure components.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.adapters.eventing import (
    EventPublisherAdapter,
    EventStoreAdapter,
    OutboxRepositoryAdapter,
)
from infrastructure.adapters.file_storage import (
    FileStorageAdapter,
    LocalFileStorage,
    S3FileStorage,
)
from infrastructure.config.settings import InfrastructureSettings


class InfrastructureFactory:
    """Factory for creating infrastructure components."""

    def __init__(self, settings: InfrastructureSettings) -> None:
        self.settings = settings

    def create_event_publisher(self) -> EventPublisherAdapter:
        """Create event publisher adapter."""
        return EventPublisherAdapter(redis_url=self.settings.eventing.redis_url)

    def create_outbox_repository(self, session: AsyncSession) -> OutboxRepositoryAdapter:
        """Create outbox repository bound to the caller's SQLAlchemy async session."""
        return OutboxRepositoryAdapter(session)

    def create_event_store(self) -> EventStoreAdapter:
        """Create event store adapter."""
        return EventStoreAdapter(db_connection=None)

    def create_file_storage(self) -> FileStorageAdapter:
        """Create file storage adapter based on configuration."""
        provider_name = self.settings.file_storage.provider.lower()

        if provider_name == "local":
            provider = LocalFileStorage(
                base_path=self.settings.file_storage.local_path,
                base_url=self.settings.file_storage.local_base_url,
            )
        elif provider_name == "s3":
            if not self.settings.file_storage.s3_bucket:
                raise ValueError("S3 bucket name is required for S3 storage")

            provider = S3FileStorage(
                bucket_name=self.settings.file_storage.s3_bucket,
                aws_access_key_id=self.settings.file_storage.aws_access_key_id,
                aws_secret_access_key=self.settings.file_storage.aws_secret_access_key,
                region=self.settings.file_storage.s3_region,
            )
        else:
            raise ValueError(f"Unknown file storage provider: {provider_name}")

        return FileStorageAdapter(provider=provider)
