"""
File storage adapters.

Implements file storage gateway interfaces for local and cloud storage.
"""

from infrastructure.adapters.file_storage.file_storage_adapter import FileStorageAdapter
from infrastructure.adapters.file_storage.local_storage import LocalFileStorage
from infrastructure.adapters.file_storage.s3_storage import S3FileStorage

__all__ = ["FileStorageAdapter", "LocalFileStorage", "S3FileStorage"]
