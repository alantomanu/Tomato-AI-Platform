"""Tests for file storage models."""

from datetime import datetime

import pytest

from file_storage.models import (
    DownloadResult,
    FileMetadata,
    FileReference,
    UploadRequest,
    UploadResult,
)


class TestFileReference:
    """Tests for FileReference model."""

    def test_create_file_reference(self) -> None:
        """Test creating a file reference."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
        )

        assert file_ref.file_id == "file_123"
        assert file_ref.file_name == "test.pdf"
        assert file_ref.content_type == "application/pdf"
        assert file_ref.created_at == datetime(2024, 1, 1, 12, 0, 0)

    def test_file_reference_is_immutable(self) -> None:
        """Test that file reference is immutable."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        with pytest.raises(AttributeError):
            file_ref.file_id = "new_id"  # type: ignore

    def test_file_reference_str(self) -> None:
        """Test string representation of file reference."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        assert "file_123" in str(file_ref)
        assert "test.pdf" in str(file_ref)


class TestFileMetadata:
    """Tests for FileMetadata model."""

    def test_create_file_metadata(self) -> None:
        """Test creating file metadata."""
        metadata = FileMetadata(
            size_bytes=1024,
            checksum="abc123",
            tags={"type": "pdf", "category": "legal-attachment"},
            owner_id="user_123",
            description="Test file",
        )

        assert metadata.size_bytes == 1024
        assert metadata.checksum == "abc123"
        assert metadata.tags == {"type": "pdf", "category": "legal-attachment"}
        assert metadata.owner_id == "user_123"
        assert metadata.description == "Test file"

    def test_file_metadata_validation_negative_size(self) -> None:
        """Test that negative size is rejected."""
        with pytest.raises(ValueError, match="size_bytes must be non-negative"):
            FileMetadata(
                size_bytes=-1,
                checksum="abc123",
                tags={},
            )

    def test_file_metadata_validation_empty_checksum(self) -> None:
        """Test that empty checksum is rejected."""
        with pytest.raises(ValueError, match="checksum cannot be empty"):
            FileMetadata(
                size_bytes=1024,
                checksum="",
                tags={},
            )

    def test_file_metadata_validation_invalid_tags(self) -> None:
        """Test that invalid tags are rejected."""
        with pytest.raises(ValueError, match="tags must be a dictionary"):
            FileMetadata(
                size_bytes=1024,
                checksum="abc123",
                tags="invalid",  # type: ignore
            )

    def test_get_tag(self) -> None:
        """Test getting a tag value."""
        metadata = FileMetadata(
            size_bytes=1024,
            checksum="abc123",
            tags={"type": "pdf"},
        )

        assert metadata.get_tag("type") == "pdf"
        assert metadata.get_tag("missing") is None
        assert metadata.get_tag("missing", "default") == "default"

    def test_has_tag(self) -> None:
        """Test checking if a tag exists."""
        metadata = FileMetadata(
            size_bytes=1024,
            checksum="abc123",
            tags={"type": "pdf"},
        )

        assert metadata.has_tag("type") is True
        assert metadata.has_tag("missing") is False

    def test_with_tag(self) -> None:
        """Test adding a tag (immutable operation)."""
        metadata = FileMetadata(
            size_bytes=1024,
            checksum="abc123",
            tags={"type": "pdf"},
        )

        new_metadata = metadata.with_tag("category", "legal-attachment")

        # Original unchanged
        assert metadata.tags == {"type": "pdf"}

        # New metadata has both tags
        assert new_metadata.tags == {"type": "pdf", "category": "legal-attachment"}
        assert new_metadata.size_bytes == 1024
        assert new_metadata.checksum == "abc123"


class TestUploadRequest:
    """Tests for UploadRequest model."""

    def test_create_upload_request(self) -> None:
        """Test creating an upload request."""
        request = UploadRequest(
            file_name="test.pdf",
            content_type="application/pdf",
            content=b"test content",
            metadata={"tenantId": "123"},
            owner_id="user_123",
        )

        assert request.file_name == "test.pdf"
        assert request.content_type == "application/pdf"
        assert request.content == b"test content"
        assert request.metadata == {"tenantId": "123"}
        assert request.owner_id == "user_123"

    def test_upload_request_validation_empty_filename(self) -> None:
        """Test that empty filename is rejected."""
        with pytest.raises(ValueError, match="file_name cannot be empty"):
            UploadRequest(
                file_name="",
                content_type="application/pdf",
                content=b"test",
            )

    def test_upload_request_validation_empty_content_type(self) -> None:
        """Test that empty content type is rejected."""
        with pytest.raises(ValueError, match="content_type cannot be empty"):
            UploadRequest(
                file_name="test.pdf",
                content_type="",
                content=b"test",
            )

    def test_upload_request_validation_empty_content(self) -> None:
        """Test that empty content is rejected."""
        with pytest.raises(ValueError, match="content cannot be empty"):
            UploadRequest(
                file_name="test.pdf",
                content_type="application/pdf",
                content=b"",
            )

    def test_upload_request_validation_invalid_metadata(self) -> None:
        """Test that invalid metadata is rejected."""
        with pytest.raises(ValueError, match="metadata must be a dictionary"):
            UploadRequest(
                file_name="test.pdf",
                content_type="application/pdf",
                content=b"test",
                metadata="invalid",  # type: ignore
            )

    def test_size_bytes(self) -> None:
        """Test getting content size."""
        request = UploadRequest(
            file_name="test.pdf",
            content_type="application/pdf",
            content=b"test content",
        )

        assert request.size_bytes == len(b"test content")

    def test_has_metadata(self) -> None:
        """Test checking if metadata key exists."""
        request = UploadRequest(
            file_name="test.pdf",
            content_type="application/pdf",
            content=b"test",
            metadata={"tenantId": "123"},
        )

        assert request.has_metadata("tenantId") is True
        assert request.has_metadata("missing") is False

    def test_get_metadata(self) -> None:
        """Test getting metadata value."""
        request = UploadRequest(
            file_name="test.pdf",
            content_type="application/pdf",
            content=b"test",
            metadata={"tenantId": "123"},
        )

        assert request.get_metadata("tenantId") == "123"
        assert request.get_metadata("missing") is None
        assert request.get_metadata("missing", "default") == "default"


class TestUploadResult:
    """Tests for UploadResult model."""

    def test_create_upload_result(self) -> None:
        """Test creating an upload result."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        result = UploadResult(
            file_reference=file_ref,
            upload_timestamp=datetime(2024, 1, 1, 12, 0, 0),
            checksum="abc123",
        )

        assert result.file_reference == file_ref
        assert result.upload_timestamp == datetime(2024, 1, 1, 12, 0, 0)
        assert result.checksum == "abc123"

    def test_upload_result_validation_empty_checksum(self) -> None:
        """Test that empty checksum is rejected."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        with pytest.raises(ValueError, match="checksum cannot be empty"):
            UploadResult(
                file_reference=file_ref,
                upload_timestamp=datetime.now(),
                checksum="",
            )

    def test_upload_result_properties(self) -> None:
        """Test upload result convenience properties."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        result = UploadResult(
            file_reference=file_ref,
            upload_timestamp=datetime.now(),
            checksum="abc123",
        )

        assert result.file_id == "file_123"
        assert result.file_name == "test.pdf"
        assert result.content_type == "application/pdf"


class TestDownloadResult:
    """Tests for DownloadResult model."""

    def test_create_download_result(self) -> None:
        """Test creating a download result."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        result = DownloadResult(
            file_reference=file_ref,
            content=b"test content",
            download_timestamp=datetime(2024, 1, 1, 12, 0, 0),
            checksum="abc123",
        )

        assert result.file_reference == file_ref
        assert result.content == b"test content"
        assert result.download_timestamp == datetime(2024, 1, 1, 12, 0, 0)
        assert result.checksum == "abc123"

    def test_download_result_validation_empty_content(self) -> None:
        """Test that empty content is rejected."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        with pytest.raises(ValueError, match="content cannot be empty"):
            DownloadResult(
                file_reference=file_ref,
                content=b"",
                download_timestamp=datetime.now(),
                checksum="abc123",
            )

    def test_download_result_validation_empty_checksum(self) -> None:
        """Test that empty checksum is rejected."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        with pytest.raises(ValueError, match="checksum cannot be empty"):
            DownloadResult(
                file_reference=file_ref,
                content=b"test",
                download_timestamp=datetime.now(),
                checksum="",
            )

    def test_download_result_properties(self) -> None:
        """Test download result convenience properties."""
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        result = DownloadResult(
            file_reference=file_ref,
            content=b"test content",
            download_timestamp=datetime.now(),
            checksum="abc123",
        )

        assert result.file_id == "file_123"
        assert result.file_name == "test.pdf"
        assert result.content_type == "application/pdf"
        assert result.size_bytes == len(b"test content")
