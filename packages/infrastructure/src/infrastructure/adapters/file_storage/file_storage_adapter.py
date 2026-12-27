"""
File Storage adapter with provider selection.

Implements the FileStorageService gateway interface from file-storage package.
"""

from infrastructure.adapters.file_storage.base import (
    FileDownload,
    FileMetadata,
    FileStorageBase,
    FileUpload,
    UploadResult,
)


class FileStorageAdapter:
    """
    File storage adapter with automatic provider selection.

    Supports multiple storage backends:
    - Local file system (development)
    - AWS S3 (production)
    - Azure Blob Storage (future)
    - Google Cloud Storage (future)

    Automatically selects available provider based on configuration.
    """

    def __init__(self, provider: FileStorageBase) -> None:
        """
        Initialize file storage adapter.

        Args:
            provider: File storage provider implementation
        """
        self.provider = provider

    async def upload(self, file: FileUpload) -> UploadResult:
        """Upload a file using configured provider."""
        if not self.provider.is_available():
            raise RuntimeError("File storage provider is not available")

        return await self.provider.upload(file)

    async def download(self, file_id: str) -> FileDownload:
        """Download a file using configured provider."""
        return await self.provider.download(file_id)

    async def delete(self, file_id: str) -> None:
        """Delete a file using configured provider."""
        await self.provider.delete(file_id)

    async def get_signed_url(self, file_id: str, expires_in: int = 3600) -> str:
        """Get a signed URL for temporary access."""
        return await self.provider.get_signed_url(file_id, expires_in)

    async def get_metadata(self, file_id: str) -> FileMetadata:
        """Get file metadata."""
        return await self.provider.get_metadata(file_id)

    def get_provider_name(self) -> str:
        """Get the name of the current provider."""
        return self.provider.__class__.__name__
