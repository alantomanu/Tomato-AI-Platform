"""
File Storage Gateway for PlatformUser Readiness Platform.

This package provides provider-agnostic abstractions for file storage operations.
It defines interfaces and models that decouple the application layer from specific
storage providers (S3, Azure, local filesystem, etc.).

## Purpose

The file-storage package serves as a gateway layer that:
- Defines clear contracts for file operations
- Abstracts away storage provider details
- Enables easy testing through interface mocking
- Allows switching storage providers without code changes

## Architecture

```
Application Layer
      ↓
File Storage Gateway (this package)
      ↓
Infrastructure Layer (implementations)
      ↓
Storage Provider (S3, Azure, GCS, Local)
```

## Usage

### Uploading Files

```python
from file_storage import FileStorageService, UploadRequest

# Create upload request
request = UploadRequest(
    file_name="signed-agreement.pdf",
    content_type="application/pdf",
    content=pdf_bytes,
    metadata={"tenantId": "123", "uploadedBy": "admin-456"},
    owner_id="admin-456",
)

# Upload file (implementation injected)
result = await file_storage_service.upload(request)
print(f"File uploaded: {result.file_id}")
```

### Downloading Files

```python
from file_storage import FileStorageService

# Download file by ID
result = await file_storage_service.download(file_id="file_12345")

# Access file content
pdf_content = result.content
print(f"Downloaded {result.file_name}: {result.size_bytes} bytes")
```

### Generating Access URLs

```python
from file_storage import FileStorageService

# Generate signed URL valid for 1 hour
url = await file_storage_service.generate_access_url(
    file_id="file_12345",
    expiration_seconds=3600
)

# Share URL with platform_user member
# URL expires automatically after 1 hour
```

### Checking File Existence

```python
from file_storage import FileStorageService

# Check if file exists
exists = await file_storage_service.exists(file_id="file_12345")
if exists:
    print("File found in storage")
```

## Models

- **FileReference**: Logical identifier for a stored file
- **FileMetadata**: Metadata associated with files
- **UploadRequest**: Request to upload a file
- **UploadResult**: Result of a file upload operation
- **DownloadResult**: Result of a file download operation

## Interfaces

- **FileStorageService**: Main interface for all file operations
- **FileUploader**: Interface specifically for upload operations
- **FileDownloader**: Interface specifically for download operations

## Design Principles

1. **Provider Independence**: No S3, Azure, or filesystem-specific code
2. **Business-Friendly Naming**: Use upload_file, not save_to_s3
3. **Logical Identifiers**: Files identified by ID, not paths or keys
4. **Testability**: All interfaces can be easily mocked
5. **Async First**: All operations are async for performance
"""

from file_storage.interfaces import (
    FileDownloader,
    FileStorageService,
    FileUploader,
    PortraitObjectStore,
)
from file_storage.models import (
    DownloadResult,
    FileMetadata,
    FileReference,
    UploadRequest,
    UploadResult,
)

__all__ = [
    # Interfaces
    "FileStorageService",
    "FileUploader",
    "FileDownloader",
    "PortraitObjectStore",
    # Models
    "FileReference",
    "FileMetadata",
    "UploadRequest",
    "UploadResult",
    "DownloadResult",
]

__version__ = "0.1.0"
