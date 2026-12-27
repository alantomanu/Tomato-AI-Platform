"""
Base file storage interface.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class FileUpload:
    """File upload information."""

    file_name: str
    content_type: str
    content: bytes
    metadata: dict[str, str] | None = None


@dataclass
class UploadResult:
    """Upload result information."""

    file_id: str
    url: str
    size: int
    uploaded_at: datetime


@dataclass
class FileDownload:
    """File download information."""

    file_name: str
    content_type: str
    content: bytes
    metadata: dict[str, Any]


@dataclass
class FileMetadata:
    """File metadata."""

    file_id: str
    file_name: str
    content_type: str
    size: int
    uploaded_by: str | None
    uploaded_at: datetime
    custom_metadata: dict[str, str] | None = None


class FileStorageBase(ABC):
    """Base class for file storage implementations."""

    @abstractmethod
    async def upload(self, file: FileUpload) -> UploadResult:
        """Upload a file."""
        pass

    @abstractmethod
    async def download(self, file_id: str) -> FileDownload:
        """Download a file."""
        pass

    @abstractmethod
    async def delete(self, file_id: str) -> None:
        """Delete a file."""
        pass

    @abstractmethod
    async def get_signed_url(self, file_id: str, expires_in: int = 3600) -> str:
        """Get a signed URL for temporary access."""
        pass

    @abstractmethod
    async def get_metadata(self, file_id: str) -> FileMetadata:
        """Get file metadata."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if storage is configured and available."""
        pass
