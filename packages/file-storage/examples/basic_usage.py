"""
Basic usage examples for file-storage package.

This demonstrates how to use the file-storage abstractions in application code.
Note: These examples use mock implementations. Real implementations live in
the infrastructure package.
"""

import asyncio
from datetime import datetime

from file_storage import (
    DownloadResult,
    FileMetadata,
    FileReference,
    FileStorageService,
    UploadRequest,
    UploadResult,
)


# Mock implementation for demonstration purposes
class MockFileStorageService(FileStorageService):
    """Mock implementation of FileStorageService for demonstration."""

    def __init__(self) -> None:
        self._files: dict[str, tuple[bytes, FileReference]] = {}
        self._counter = 0

    async def upload(self, request: UploadRequest) -> UploadResult:
        """Upload a file (mock implementation)."""
        self._counter += 1
        file_id = f"file_{self._counter}"

        file_ref = FileReference(
            file_id=file_id,
            file_name=request.file_name,
            content_type=request.content_type,
            created_at=datetime.now(),
        )

        self._files[file_id] = (request.content, file_ref)

        return UploadResult(
            file_reference=file_ref,
            upload_timestamp=datetime.now(),
            checksum=f"checksum_{file_id}",
        )

    async def download(self, file_id: str) -> DownloadResult:
        """Download a file (mock implementation)."""
        if file_id not in self._files:
            raise FileNotFoundError(f"File not found: {file_id}")

        content, file_ref = self._files[file_id]

        return DownloadResult(
            file_reference=file_ref,
            content=content,
            download_timestamp=datetime.now(),
            checksum=f"checksum_{file_id}",
        )

    async def delete(self, file_id: str) -> None:
        """Delete a file (mock implementation)."""
        if file_id not in self._files:
            raise FileNotFoundError(f"File not found: {file_id}")
        del self._files[file_id]

    async def exists(self, file_id: str) -> bool:
        """Check if file exists (mock implementation)."""
        return file_id in self._files

    async def get_metadata(self, file_id: str) -> FileMetadata:
        """Get file metadata (mock implementation)."""
        if file_id not in self._files:
            raise FileNotFoundError(f"File not found: {file_id}")

        content, file_ref = self._files[file_id]

        return FileMetadata(
            size_bytes=len(content),
            checksum=f"checksum_{file_id}",
            tags={},
        )

    async def get_reference(self, file_id: str) -> FileReference:
        """Get file reference (mock implementation)."""
        if file_id not in self._files:
            raise FileNotFoundError(f"File not found: {file_id}")

        _, file_ref = self._files[file_id]
        return file_ref

    async def generate_access_url(
        self, file_id: str, expiration_seconds: int = 3600
    ) -> str:
        """Generate access URL (mock implementation)."""
        if file_id not in self._files:
            raise FileNotFoundError(f"File not found: {file_id}")

        return f"https://mock-storage.example.com/files/{file_id}?expires={expiration_seconds}"

    async def list_files(
        self, prefix: str | None = None, limit: int = 100
    ) -> list[FileReference]:
        """List files (mock implementation)."""
        refs = [ref for _, ref in self._files.values()]
        return refs[:limit]


async def example_upload() -> None:
    """Example: Upload a file."""
    print("\n=== Example: Upload File ===")

    storage = MockFileStorageService()

    # Create upload request
    request = UploadRequest(
        file_name="tenant-artifact.pdf",
        content_type="application/pdf",
        content=b"Mock PDF content here...",
        metadata={
            "tenantId": "123",
            "uploadedBy": "admin-456",
            "category": "tenant-artifact",
        },
        owner_id="admin-456",
    )

    # Upload file
    result = await storage.upload(request)

    print("✓ File uploaded successfully")
    print(f"  File ID: {result.file_id}")
    print(f"  File name: {result.file_name}")
    print(f"  Content type: {result.content_type}")
    print(f"  Checksum: {result.checksum}")
    print(f"  Uploaded at: {result.upload_timestamp}")

    return result.file_id


async def example_download(file_id: str) -> None:
    """Example: Download a file."""
    print("\n=== Example: Download File ===")

    storage = MockFileStorageService()

    # First upload a file
    request = UploadRequest(
        file_name="test.pdf",
        content_type="application/pdf",
        content=b"Test content",
    )
    upload_result = await storage.upload(request)
    file_id = upload_result.file_id

    # Download the file
    result = await storage.download(file_id)

    print("✓ File downloaded successfully")
    print(f"  File ID: {result.file_id}")
    print(f"  File name: {result.file_name}")
    print(f"  Size: {result.size_bytes} bytes")
    print(f"  Content preview: {result.content[:50]}...")


async def example_check_exists() -> None:
    """Example: Check if file exists."""
    print("\n=== Example: Check File Exists ===")

    storage = MockFileStorageService()

    # Upload a file
    request = UploadRequest(
        file_name="test.pdf",
        content_type="application/pdf",
        content=b"Test content",
    )
    result = await storage.upload(request)
    file_id = result.file_id

    # Check if exists
    exists = await storage.exists(file_id)
    print(f"✓ File {file_id} exists: {exists}")

    # Check non-existent file
    exists = await storage.exists("nonexistent")
    print(f"✓ File nonexistent exists: {exists}")


async def example_generate_url() -> None:
    """Example: Generate signed URL."""
    print("\n=== Example: Generate Signed URL ===")

    storage = MockFileStorageService()

    # Upload a file
    request = UploadRequest(
        file_name="shared-document.pdf",
        content_type="application/pdf",
        content=b"Shared content",
    )
    result = await storage.upload(request)
    file_id = result.file_id

    # Generate signed URL valid for 1 hour
    url = await storage.generate_access_url(file_id, expiration_seconds=3600)

    print("✓ Generated signed URL")
    print(f"  URL: {url}")
    print("  Valid for: 1 hour")


async def example_delete() -> None:
    """Example: Delete a file."""
    print("\n=== Example: Delete File ===")

    storage = MockFileStorageService()

    # Upload a file
    request = UploadRequest(
        file_name="temp.pdf",
        content_type="application/pdf",
        content=b"Temporary content",
    )
    result = await storage.upload(request)
    file_id = result.file_id

    print(f"✓ File uploaded: {file_id}")

    # Check exists before delete
    exists = await storage.exists(file_id)
    print(f"  Before delete - exists: {exists}")

    # Delete the file
    await storage.delete(file_id)
    print("✓ File deleted")

    # Check exists after delete
    exists = await storage.exists(file_id)
    print(f"  After delete - exists: {exists}")


async def example_get_metadata() -> None:
    """Example: Get file metadata."""
    print("\n=== Example: Get File Metadata ===")

    storage = MockFileStorageService()

    # Upload a file
    request = UploadRequest(
        file_name="document.pdf",
        content_type="application/pdf",
        content=b"Document content with some data...",
    )
    result = await storage.upload(request)
    file_id = result.file_id

    # Get metadata
    metadata = await storage.get_metadata(file_id)

    print("✓ Retrieved metadata")
    print(f"  Size: {metadata.size_bytes} bytes")
    print(f"  Checksum: {metadata.checksum}")


async def example_application_service() -> None:
    """Example: Using storage in an application service."""
    print("\n=== Example: Application Service Pattern ===")

    class TenantArtifactService:
        """Application service that uses file storage."""

        def __init__(self, storage: FileStorageService):
            self.storage = storage

        async def upload_tenant_artifact(
            self, tenant_id: str, file_name: str, content: bytes
        ) -> str:
            """Upload a tenant-scoped artifact and return file ID."""
            request = UploadRequest(
                file_name=file_name,
                content_type="application/pdf",
                content=content,
                metadata={
                    "tenantId": tenant_id,
                    "category": "tenant-artifact",
                },
            )

            result = await self.storage.upload(request)
            return result.file_id

        async def get_tenant_artifact(self, file_id: str) -> bytes:
            """Download tenant artifact content."""
            result = await self.storage.download(file_id)
            return result.content

    # Use the service
    storage = MockFileStorageService()
    service = TenantArtifactService(storage)

    # Upload material
    file_id = await service.upload_tenant_artifact(
        tenant_id="tenant_123",
        file_name="agreement.pdf",
        content=b"Artifact content...",
    )

    print("✓ Uploaded via application service")
    print(f"  File ID: {file_id}")

    # Download material
    content = await service.get_tenant_artifact(file_id)
    print("✓ Downloaded via application service")
    print(f"  Content size: {len(content)} bytes")


async def main() -> None:
    """Run all examples."""
    print("=" * 60)
    print("File Storage Package - Usage Examples")
    print("=" * 60)

    await example_upload()
    await example_download("file_1")
    await example_check_exists()
    await example_generate_url()
    await example_delete()
    await example_get_metadata()
    await example_application_service()

    print("\n" + "=" * 60)
    print("All examples completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
