"""
File storage models for the PlatformUser Readiness Platform.

Provides provider-agnostic models for file operations:
- FileReference: Logical identifier for stored files
- FileMetadata: Metadata associated with files
- UploadRequest: Request to upload a file
- UploadResult: Result of a file upload operation
- DownloadResult: Result of a file download operation
"""

from file_storage.models.download_result import DownloadResult
from file_storage.models.file_metadata import FileMetadata
from file_storage.models.file_reference import FileReference
from file_storage.models.upload_request import UploadRequest
from file_storage.models.upload_result import UploadResult

__all__ = [
    "FileReference",
    "FileMetadata",
    "UploadRequest",
    "UploadResult",
    "DownloadResult",
]
