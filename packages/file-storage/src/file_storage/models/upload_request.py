"""
UploadRequest model.

Represents a request to upload a file to storage.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class UploadRequest:
    """
    Request to upload a file.

    This model represents the data needed to upload a file to storage.
    It is provider-agnostic and does not expose implementation details.

    Attributes:
        file_name: Name of the file to upload
        content_type: MIME type of the file
        content: Binary content of the file
        metadata: Optional metadata tags for the file (e.g., tenantId, uploadedBy)
        owner_id: Optional identifier of the user or entity uploading the file
    """

    file_name: str
    content_type: str
    content: bytes
    metadata: dict[str, str] | None = None
    owner_id: str | None = None

    def __post_init__(self) -> None:
        """Validate upload request."""
        if not self.file_name:
            raise ValueError("file_name cannot be empty")
        if not self.content_type:
            raise ValueError("content_type cannot be empty")
        if not self.content:
            raise ValueError("content cannot be empty")
        if self.metadata is not None and not isinstance(self.metadata, dict):
            raise ValueError("metadata must be a dictionary")

    @property
    def size_bytes(self) -> int:
        """Get the size of the content in bytes."""
        return len(self.content)

    def has_metadata(self, key: str) -> bool:
        """
        Check if metadata contains a specific key.

        Args:
            key: Metadata key to check

        Returns:
            True if key exists, False otherwise
        """
        return self.metadata is not None and key in self.metadata

    def get_metadata(self, key: str, default: str | None = None) -> str | None:
        """
        Get metadata value by key.

        Args:
            key: Metadata key to retrieve
            default: Default value if key not found

        Returns:
            Metadata value or default
        """
        if self.metadata is None:
            return default
        return self.metadata.get(key, default)
