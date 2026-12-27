"""
DownloadResult model.

Represents the result of a file download operation.
"""

from dataclasses import dataclass
from datetime import datetime

from file_storage.models.file_reference import FileReference


@dataclass(frozen=True)
class DownloadResult:
    """
    Result of a file download operation.

    This model represents the outcome of downloading a file from storage.
    It includes both the file content and metadata.

    Attributes:
        file_reference: Reference to the downloaded file
        content: Binary content of the file
        download_timestamp: Timestamp when the download completed
        checksum: Checksum of the downloaded file for integrity verification
    """

    file_reference: FileReference
    content: bytes
    download_timestamp: datetime
    checksum: str

    def __post_init__(self) -> None:
        """Validate download result."""
        if not self.content:
            raise ValueError("content cannot be empty")
        if not self.checksum:
            raise ValueError("checksum cannot be empty")

    @property
    def file_id(self) -> str:
        """Get the file ID from the file reference."""
        return self.file_reference.file_id

    @property
    def file_name(self) -> str:
        """Get the file name from the file reference."""
        return self.file_reference.file_name

    @property
    def content_type(self) -> str:
        """Get the content type from the file reference."""
        return self.file_reference.content_type

    @property
    def size_bytes(self) -> int:
        """Get the size of the content in bytes."""
        return len(self.content)

    def __str__(self) -> str:
        """Return string representation of the download result."""
        return f"DownloadResult(file_id={self.file_id}, file_name={self.file_name})"
