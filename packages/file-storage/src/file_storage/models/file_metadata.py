"""
FileMetadata model.

Represents metadata associated with a stored file.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FileMetadata:
    """
    Metadata associated with a stored file.

    This model captures additional information about files that can be used
    for business logic, access control, or organization.

    Attributes:
        size_bytes: Size of the file in bytes
        checksum: File checksum (e.g., MD5, SHA256) for integrity verification
        tags: Key-value pairs for categorizing and organizing files
        owner_id: Identifier of the user or entity that owns the file
        description: Optional human-readable description of the file
    """

    size_bytes: int
    checksum: str
    tags: dict[str, str]
    owner_id: str | None = None
    description: str | None = None

    def __post_init__(self) -> None:
        """Validate metadata."""
        if self.size_bytes < 0:
            raise ValueError("size_bytes must be non-negative")
        if not self.checksum:
            raise ValueError("checksum cannot be empty")
        if not isinstance(self.tags, dict):
            raise ValueError("tags must be a dictionary")

    def get_tag(self, key: str, default: str | None = None) -> str | None:
        """
        Get a tag value by key.

        Args:
            key: Tag key to retrieve
            default: Default value if key not found

        Returns:
            Tag value or default
        """
        return self.tags.get(key, default)

    def has_tag(self, key: str) -> bool:
        """
        Check if a tag exists.

        Args:
            key: Tag key to check

        Returns:
            True if tag exists, False otherwise
        """
        return key in self.tags

    def with_tag(self, key: str, value: str) -> "FileMetadata":
        """
        Create a new FileMetadata with an additional tag.

        Args:
            key: Tag key to add
            value: Tag value to add

        Returns:
            New FileMetadata instance with the tag added
        """
        new_tags = {**self.tags, key: value}
        return FileMetadata(
            size_bytes=self.size_bytes,
            checksum=self.checksum,
            tags=new_tags,
            owner_id=self.owner_id,
            description=self.description,
        )
