"""
File storage interfaces for the PlatformUser Readiness Platform.

Defines provider-agnostic interfaces for file storage operations:
- FileStorageService: Main interface for file operations
- FileUploader: Interface for file upload operations
- FileDownloader: Interface for file download operations
- SecureBiometricStorage: Interface for secure biometric data storage
"""

from file_storage.interfaces.file_downloader import FileDownloader
from file_storage.interfaces.file_storage_service import FileStorageService
from file_storage.interfaces.file_uploader import FileUploader
from file_storage.interfaces.portrait_object_store import PortraitObjectStore
from file_storage.interfaces.secure_biometric_storage import (
    BiometricDataDownloadRequest,
    BiometricDataDownloadResult,
    BiometricDataUploadRequest,
    BiometricDataUploadResult,
    SecureBiometricStorage,
)

__all__ = [
    "FileStorageService",
    "FileUploader",
    "FileDownloader",
    "SecureBiometricStorage",
    "BiometricDataUploadRequest",
    "BiometricDataUploadResult",
    "BiometricDataDownloadRequest",
    "BiometricDataDownloadResult",
    "PortraitObjectStore",
]
