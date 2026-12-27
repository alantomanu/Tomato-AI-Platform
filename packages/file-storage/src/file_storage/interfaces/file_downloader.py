"""
FileDownloader interface.

Defines the contract for file download operations.
"""

from abc import ABC, abstractmethod

from file_storage.models.download_result import DownloadResult
from file_storage.models.file_reference import FileReference


class FileDownloader(ABC):
    """
    Interface for file download operations.

    This interface defines the contract for downloading files from storage.
    Implementations handle the actual retrieval mechanics while maintaining
    a consistent API.

    Example implementations:
        - S3FileDownloader: Downloads from AWS S3
        - AzureBlobDownloader: Downloads from Azure Blob Storage
        - LocalFileDownloader: Downloads from local filesystem
    """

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
    async def download_by_reference(self, file_reference: FileReference) -> DownloadResult:
        """
        Download a file using a file reference.

        Args:
            file_reference: Reference to the file to download

        Returns:
            DownloadResult with file content and metadata

        Raises:
            FileNotFoundError: If file does not exist
            RuntimeError: If download fails due to storage errors
        """
        pass

    @abstractmethod
    async def download_batch(self, file_ids: list[str]) -> list[DownloadResult]:
        """
        Download multiple files from storage in a batch.

        Args:
            file_ids: List of file identifiers to download

        Returns:
            List of download results in the same order as file_ids

        Raises:
            FileNotFoundError: If any file does not exist
            RuntimeError: If batch download fails
        """
        pass
