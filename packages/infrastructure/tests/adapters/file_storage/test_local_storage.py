"""
Tests for local file storage.
"""

import tempfile
from pathlib import Path

import pytest

from infrastructure.adapters.file_storage.base import FileUpload
from infrastructure.adapters.file_storage.local_storage import LocalFileStorage


class TestLocalFileStorage:
    """Test local file storage."""

    @pytest.fixture
    def temp_storage_dir(self) -> Path:
        """Create temporary storage directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture
    def storage(self, temp_storage_dir: Path) -> LocalFileStorage:
        """Create local file storage instance."""
        return LocalFileStorage(
            base_path=str(temp_storage_dir), base_url="http://localhost:8000/files"
        )

    async def test_upload_file(self, storage: LocalFileStorage) -> None:
        """Test file upload."""
        file_upload = FileUpload(
            file_name="test.txt",
            content_type="text/plain",
            content=b"test content",
            metadata={"author": "test"},
        )

        result = await storage.upload(file_upload)

        assert result.file_id is not None
        assert result.size == len(b"test content")
        assert "test.txt" in result.url or result.file_id in result.url

    async def test_download_file(self, storage: LocalFileStorage) -> None:
        """Test file download."""
        # Upload first
        file_upload = FileUpload(
            file_name="test.txt", content_type="text/plain", content=b"test content"
        )
        upload_result = await storage.upload(file_upload)

        # Download
        download = await storage.download(upload_result.file_id)

        assert download.file_name == "test.txt"
        assert download.content_type == "text/plain"
        assert download.content == b"test content"

    async def test_delete_file(self, storage: LocalFileStorage) -> None:
        """Test file deletion."""
        # Upload first
        file_upload = FileUpload(
            file_name="test.txt", content_type="text/plain", content=b"test content"
        )
        upload_result = await storage.upload(file_upload)

        # Delete
        await storage.delete(upload_result.file_id)

        # Verify deletion
        with pytest.raises(FileNotFoundError):
            await storage.download(upload_result.file_id)

    async def test_get_metadata(self, storage: LocalFileStorage) -> None:
        """Test getting file metadata."""
        # Upload first
        file_upload = FileUpload(
            file_name="test.txt",
            content_type="text/plain",
            content=b"test content",
            metadata={"author": "test"},
        )
        upload_result = await storage.upload(file_upload)

        # Get metadata
        metadata = await storage.get_metadata(upload_result.file_id)

        assert metadata.file_name == "test.txt"
        assert metadata.content_type == "text/plain"
        assert metadata.size == len(b"test content")

    def test_is_available(self, storage: LocalFileStorage) -> None:
        """Test storage availability check."""
        assert storage.is_available()
