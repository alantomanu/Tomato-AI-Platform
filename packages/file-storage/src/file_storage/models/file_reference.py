"""
FileReference model.

Represents a logical identifier for a stored file.
This abstraction avoids exposing storage-specific details like S3 keys or file paths.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class FileReference:
    """
    Logical reference to a stored file.

    This model provides a provider-agnostic way to identify files.
    The actual storage location (S3 bucket, Azure container, local path) is
    handled by the infrastructure layer.

    Attributes:
        file_id: Unique identifier for the file
        file_name: Original file name
        content_type: MIME type of the file (e.g., 'application/pdf', 'image/png')
        created_at: Timestamp when the file was uploaded
    """

    file_id: str
    file_name: str
    content_type: str
    created_at: datetime

    def __str__(self) -> str:
        """Return string representation of the file reference."""
        return f"FileReference(file_id={self.file_id}, file_name={self.file_name})"

    def __repr__(self) -> str:
        """Return detailed representation of the file reference."""
        return (
            f"FileReference(file_id={self.file_id!r}, file_name={self.file_name!r}, "
            f"content_type={self.content_type!r}, created_at={self.created_at!r})"
        )
