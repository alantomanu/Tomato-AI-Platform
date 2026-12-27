"""Gateway interfaces for external service interactions."""

from typing import Any, Protocol


class IEventPublisher(Protocol):
    """Interface for event publishing (eventing gateway)."""

    async def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        """Publish domain event."""
        ...

    async def publish_batch(self, events: list[dict[str, Any]]) -> None:
        """Publish multiple events."""
        ...


class IFileStorageService(Protocol):
    """Interface for file storage operations (file-storage gateway)."""

    async def upload_file(
        self, file_path: str, content: bytes, metadata: dict[str, Any] | None = None
    ) -> str:
        """Upload file and return storage URL."""
        ...

    async def download_file(self, file_url: str) -> bytes:
        """Download file from storage."""
        ...

    async def delete_file(self, file_url: str) -> None:
        """Delete file from storage."""
        ...

    async def get_file_metadata(self, file_url: str) -> dict[str, Any]:
        """Get file metadata."""
        ...
