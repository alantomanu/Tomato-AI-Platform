"""
UploadResult model.

Represents the result of a file upload operation.
"""

from dataclasses import dataclass
from datetime import datetime

from file_storage.models.file_reference import FileReference


@dataclass(frozen=True)
class UploadResult:
    """
    Result of a file upload operation.

    This model represents the outcome of uploading a file to storage.
    It provides information needed to reference and access the uploaded file.

    Attributes:
        file_reference: Reference to the uploaded file
        upload_timestamp: Timestamp when the upload completed
        checksum: Checksum of the uploaded file for integrity verification
    """

    file_reference: FileReference
    upload_timestamp: datetime
    checksum: str

    def __post_init__(self) -> None:
        """Validate upload result."""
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

    def __str__(self) -> str:
        """Return string representation of the upload result."""
        return f"UploadResult(file_id={self.file_id}, file_name={self.file_name})"
