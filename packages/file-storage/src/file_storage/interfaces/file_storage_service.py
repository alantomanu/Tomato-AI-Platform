"""
FileStorageService interface.

Defines the main contract for file storage operations.
"""

from abc import ABC, abstractmethod

from file_storage.models.download_result import DownloadResult
from file_storage.models.file_metadata import FileMetadata
from file_storage.models.file_reference import FileReference
from file_storage.models.upload_request import UploadRequest
from file_storage.models.upload_result import UploadResult


class FileStorageService(ABC):
    """
    Main interface for file storage operations.

    This interface defines the complete contract for managing files in storage.
    It combines upload, download, deletion, and URL generation operations.

    Implementations must provide concrete storage mechanics (S3, Azure, local, etc.)
    while adhering to this provider-agnostic interface.

    Example implementations:
        - S3FileStorageService: Uses AWS S3 for storage
        - AzureBlobStorageService: Uses Azure Blob Storage
        - LocalFileStorageService: Uses local filesystem
    """

    @abstractmethod
    async def upload(self, request: UploadRequest) -> UploadResult:
        """
        Upload a file to storage.

        Args:
            request: Upload request containing file data and metadata

        Returns:
            UploadResult with file reference and upload metadata

        Raises:
            ValueError: If request is invalid
            RuntimeError: If upload fails due to storage errors
        """
        pass

    @abstractmethod
    async def download(self, file_id: str) -> DownloadResult:
        """
        Download a file from storage.

        Args:
            file_id: Unique identifier of the file to download

        Returns:
            DownloadResult with file content and metadata

        Raises:
            FileNotFoundError: If file does not exist
            RuntimeError: If download fails due to storage errors
        """
        pass

    @abstractmethod
    async def delete(self, file_id: str) -> None:
        """
        Delete a file from storage.

        Args:
            file_id: Unique identifier of the file to delete

        Raises:
            FileNotFoundError: If file does not exist
            RuntimeError: If deletion fails due to storage errors
        """
        pass

    @abstractmethod
    async def exists(self, file_id: str) -> bool:
        """
        Check if a file exists in storage.

        Args:
            file_id: Unique identifier of the file to check

        Returns:
            True if file exists, False otherwise

        Raises:
            RuntimeError: If existence check fails due to storage errors
        """
        pass

    @abstractmethod
    async def get_metadata(self, file_id: str) -> FileMetadata:
        """
        Get metadata for a file.

        Args:
            file_id: Unique identifier of the file

        Returns:
            FileMetadata containing file information

        Raises:
            FileNotFoundError: If file does not exist
            RuntimeError: If metadata retrieval fails
        """
        pass

    @abstractmethod
    async def get_reference(self, file_id: str) -> FileReference:
        """
        Get a reference to a file without downloading its content.

        Args:
            file_id: Unique identifier of the file

        Returns:
            FileReference containing file identification information

        Raises:
            FileNotFoundError: If file does not exist
            RuntimeError: If reference retrieval fails
        """
        pass

    @abstractmethod
    async def generate_access_url(
        self, file_id: str, expiration_seconds: int = 3600
    ) -> str:
        """
        Generate a temporary signed URL for accessing a file.

        This allows secure, time-limited access to files without requiring
        authentication credentials. The URL expires after the specified duration.

        Args:
            file_id: Unique identifier of the file
            expiration_seconds: Number of seconds until URL expires (default: 3600 = 1 hour)

        Returns:
            Signed URL string that can be used to access the file

        Raises:
            FileNotFoundError: If file does not exist
            ValueError: If expiration_seconds is invalid
            RuntimeError: If URL generation fails
        """
        pass

    @abstractmethod
    async def list_files(
        self, prefix: str | None = None, limit: int = 100
    ) -> list[FileReference]:
        """
        List files in storage.

        Args:
            prefix: Optional prefix to filter files (e.g., by folder or category)
            limit: Maximum number of files to return

        Returns:
            List of file references matching the criteria

        Raises:
            ValueError: If limit is invalid
            RuntimeError: If listing fails
        """
        pass
