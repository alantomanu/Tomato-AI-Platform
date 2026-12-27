"""Tests for file storage interfaces."""

from datetime import datetime

import pytest

from file_storage.interfaces import (
    FileDownloader,
    FileStorageService,
    FileUploader,
)
from file_storage.models import (
    DownloadResult,
    FileMetadata,
    FileReference,
    UploadRequest,
    UploadResult,
)


class TestFileStorageServiceInterface:
    """Tests for FileStorageService interface."""

    def test_interface_is_abstract(self) -> None:
        """Test that FileStorageService cannot be instantiated directly."""
        with pytest.raises(TypeError):
            FileStorageService()  # type: ignore

    def test_can_implement_interface(self) -> None:
        """Test that FileStorageService can be implemented."""

        class MockFileStorageService(FileStorageService):
            async def upload(self, request: UploadRequest) -> UploadResult:
                file_ref = FileReference(
                    file_id="file_123",
                    file_name=request.file_name,
                    content_type=request.content_type,
                    created_at=datetime.now(),
                )
                return UploadResult(
                    file_reference=file_ref,
                    upload_timestamp=datetime.now(),
                    checksum="abc123",
                )

            async def download(self, file_id: str) -> DownloadResult:
                file_ref = FileReference(
                    file_id=file_id,
                    file_name="test.pdf",
                    content_type="application/pdf",
                    created_at=datetime.now(),
                )
                return DownloadResult(
                    file_reference=file_ref,
                    content=b"test",
                    download_timestamp=datetime.now(),
                    checksum="abc123",
                )

            async def delete(self, file_id: str) -> None:
                pass

            async def exists(self, file_id: str) -> bool:
                return True

            async def get_metadata(self, file_id: str) -> FileMetadata:
                return FileMetadata(
                    size_bytes=1024,
                    checksum="abc123",
                    tags={},
                )

            async def get_reference(self, file_id: str) -> FileReference:
                return FileReference(
                    file_id=file_id,
                    file_name="test.pdf",
                    content_type="application/pdf",
                    created_at=datetime.now(),
                )

            async def generate_access_url(
                self, file_id: str, expiration_seconds: int = 3600
            ) -> str:
                return f"https://example.com/files/{file_id}"

            async def list_files(
                self, prefix: str | None = None, limit: int = 100
            ) -> list[FileReference]:
                return []

        # Should be able to instantiate
        service = MockFileStorageService()
        assert isinstance(service, FileStorageService)

    @pytest.mark.asyncio
    async def test_mock_implementation_upload(self) -> None:
        """Test that mock implementation can upload."""

        class MockFileStorageService(FileStorageService):
            async def upload(self, request: UploadRequest) -> UploadResult:
                file_ref = FileReference(
                    file_id="file_123",
                    file_name=request.file_name,
                    content_type=request.content_type,
                    created_at=datetime.now(),
                )
                return UploadResult(
                    file_reference=file_ref,
                    upload_timestamp=datetime.now(),
                    checksum="abc123",
                )

            async def download(self, file_id: str) -> DownloadResult:
                raise NotImplementedError

            async def delete(self, file_id: str) -> None:
                raise NotImplementedError

            async def exists(self, file_id: str) -> bool:
                raise NotImplementedError

            async def get_metadata(self, file_id: str) -> FileMetadata:
                raise NotImplementedError

            async def get_reference(self, file_id: str) -> FileReference:
                raise NotImplementedError

            async def generate_access_url(
                self, file_id: str, expiration_seconds: int = 3600
            ) -> str:
                raise NotImplementedError

            async def list_files(
                self, prefix: str | None = None, limit: int = 100
            ) -> list[FileReference]:
                raise NotImplementedError

        service = MockFileStorageService()
        request = UploadRequest(
            file_name="test.pdf",
            content_type="application/pdf",
            content=b"test",
        )

        result = await service.upload(request)

        assert result.file_name == "test.pdf"
        assert result.content_type == "application/pdf"


class TestFileUploaderInterface:
    """Tests for FileUploader interface."""

    def test_interface_is_abstract(self) -> None:
        """Test that FileUploader cannot be instantiated directly."""
        with pytest.raises(TypeError):
            FileUploader()  # type: ignore

    def test_can_implement_interface(self) -> None:
        """Test that FileUploader can be implemented."""

        class MockFileUploader(FileUploader):
            async def upload(self, request: UploadRequest) -> UploadResult:
                file_ref = FileReference(
                    file_id="file_123",
                    file_name=request.file_name,
                    content_type=request.content_type,
                    created_at=datetime.now(),
                )
                return UploadResult(
                    file_reference=file_ref,
                    upload_timestamp=datetime.now(),
                    checksum="abc123",
                )

            async def upload_batch(
                self, requests: list[UploadRequest]
            ) -> list[UploadResult]:
                return []

        uploader = MockFileUploader()
        assert isinstance(uploader, FileUploader)

    @pytest.mark.asyncio
    async def test_mock_implementation_upload_batch(self) -> None:
        """Test that mock implementation can upload batch."""

        class MockFileUploader(FileUploader):
            async def upload(self, request: UploadRequest) -> UploadResult:
                raise NotImplementedError

            async def upload_batch(
                self, requests: list[UploadRequest]
            ) -> list[UploadResult]:
                results = []
                for req in requests:
                    file_ref = FileReference(
                        file_id=f"file_{len(results)}",
                        file_name=req.file_name,
                        content_type=req.content_type,
                        created_at=datetime.now(),
                    )
                    results.append(
                        UploadResult(
                            file_reference=file_ref,
                            upload_timestamp=datetime.now(),
                            checksum="abc123",
                        )
                    )
                return results

        uploader = MockFileUploader()
        requests = [
            UploadRequest(
                file_name="test1.pdf",
                content_type="application/pdf",
                content=b"test1",
            ),
            UploadRequest(
                file_name="test2.pdf",
                content_type="application/pdf",
                content=b"test2",
            ),
        ]

        results = await uploader.upload_batch(requests)

        assert len(results) == 2
        assert results[0].file_name == "test1.pdf"
        assert results[1].file_name == "test2.pdf"


class TestFileDownloaderInterface:
    """Tests for FileDownloader interface."""

    def test_interface_is_abstract(self) -> None:
        """Test that FileDownloader cannot be instantiated directly."""
        with pytest.raises(TypeError):
            FileDownloader()  # type: ignore

    def test_can_implement_interface(self) -> None:
        """Test that FileDownloader can be implemented."""

        class MockFileDownloader(FileDownloader):
            async def download(self, file_id: str) -> DownloadResult:
                file_ref = FileReference(
                    file_id=file_id,
                    file_name="test.pdf",
                    content_type="application/pdf",
                    created_at=datetime.now(),
                )
                return DownloadResult(
                    file_reference=file_ref,
                    content=b"test",
                    download_timestamp=datetime.now(),
                    checksum="abc123",
                )

            async def download_by_reference(
                self, file_reference: FileReference
            ) -> DownloadResult:
                return DownloadResult(
                    file_reference=file_reference,
                    content=b"test",
                    download_timestamp=datetime.now(),
                    checksum="abc123",
                )

            async def download_batch(self, file_ids: list[str]) -> list[DownloadResult]:
                return []

        downloader = MockFileDownloader()
        assert isinstance(downloader, FileDownloader)

    @pytest.mark.asyncio
    async def test_mock_implementation_download_by_reference(self) -> None:
        """Test that mock implementation can download by reference."""

        class MockFileDownloader(FileDownloader):
            async def download(self, file_id: str) -> DownloadResult:
                raise NotImplementedError

            async def download_by_reference(
                self, file_reference: FileReference
            ) -> DownloadResult:
                return DownloadResult(
                    file_reference=file_reference,
                    content=b"test content",
                    download_timestamp=datetime.now(),
                    checksum="abc123",
                )

            async def download_batch(self, file_ids: list[str]) -> list[DownloadResult]:
                raise NotImplementedError

        downloader = MockFileDownloader()
        file_ref = FileReference(
            file_id="file_123",
            file_name="test.pdf",
            content_type="application/pdf",
            created_at=datetime.now(),
        )

        result = await downloader.download_by_reference(file_ref)

        assert result.file_id == "file_123"
        assert result.content == b"test content"
