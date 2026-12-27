"""
FileUploader interface.

Defines the contract for file upload operations.
"""

from abc import ABC, abstractmethod

from file_storage.models.upload_request import UploadRequest
from file_storage.models.upload_result import UploadResult


class FileUploader(ABC):
    """
    Interface for file upload operations.

    This interface defines the contract for uploading files to storage.
    Implementations handle the actual storage mechanics (S3, Azure, local, etc.)
    while maintaining a consistent API.

    Example implementations:
        - S3FileUploader: Uploads to AWS S3
        - AzureBlobUploader: Uploads to Azure Blob Storage
        - LocalFileUploader: Uploads to local filesystem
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
    async def upload_batch(self, requests: list[UploadRequest]) -> list[UploadResult]:
        """
        Upload multiple files to storage in a batch.

        Args:
            requests: List of upload requests

        Returns:
            List of upload results in the same order as requests

        Raises:
            ValueError: If any request is invalid
            RuntimeError: If batch upload fails
        """
        pass
