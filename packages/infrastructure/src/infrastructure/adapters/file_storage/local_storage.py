"""
Local file system storage implementation.
"""

import os
import uuid
from datetime import datetime
from pathlib import Path

from infrastructure.adapters.file_storage.base import (
    FileDownload,
    FileMetadata,
    FileStorageBase,
    FileUpload,
    UploadResult,
)


class LocalFileStorage(FileStorageBase):
    """
    Local file system storage implementation.

    Suitable for development and testing. Not recommended for production.

    Features:
    - Store files in local directory
    - Generate unique file IDs
    - Store metadata as JSON sidecar files
    """

    def __init__(self, base_path: str = "./storage", base_url: str = "http://localhost:8000/files") -> None:
        """
        Initialize local file storage.

        Args:
            base_path: Base directory for file storage
            base_url: Base URL for file access
        """
        self.base_path = Path(base_path)
        self.base_url = base_url
        self.base_path.mkdir(parents=True, exist_ok=True)

    async def upload(self, file: FileUpload) -> UploadResult:
        """Upload file to local storage."""
        # Generate unique file ID
        file_id = str(uuid.uuid4())
        file_path = self.base_path / file_id

        # Write file content
        file_path.write_bytes(file.content)

        # Store metadata
        metadata = {
            "file_name": file.file_name,
            "content_type": file.content_type,
            "size": len(file.content),
            "uploaded_at": datetime.now().isoformat(),
            "custom_metadata": file.metadata or {},
        }

        import json

        metadata_path = self.base_path / f"{file_id}.meta"
        metadata_path.write_text(json.dumps(metadata))

        return UploadResult(
            file_id=file_id,
            url=f"{self.base_url}/{file_id}",
            size=len(file.content),
            uploaded_at=datetime.now(),
        )

    async def download(self, file_id: str) -> FileDownload:
        """Download file from local storage."""
        file_path = self.base_path / file_id

        if not file_path.exists():
            raise FileNotFoundError(f"File {file_id} not found")

        content = file_path.read_bytes()
        metadata = await self.get_metadata(file_id)

        return FileDownload(
            file_name=metadata.file_name,
            content_type=metadata.content_type,
            content=content,
            metadata={"file_id": file_id, "size": metadata.size},
        )

    async def delete(self, file_id: str) -> None:
        """Delete file from local storage."""
        file_path = self.base_path / file_id
        metadata_path = self.base_path / f"{file_id}.meta"

        if file_path.exists():
            file_path.unlink()

        if metadata_path.exists():
            metadata_path.unlink()

    async def get_signed_url(self, file_id: str, expires_in: int = 3600) -> str:
        """Get URL for file access (no signing for local storage)."""
        return f"{self.base_url}/{file_id}"

    async def get_metadata(self, file_id: str) -> FileMetadata:
        """Get file metadata."""
        import json

        metadata_path = self.base_path / f"{file_id}.meta"

        if not metadata_path.exists():
            raise FileNotFoundError(f"Metadata for file {file_id} not found")

        metadata = json.loads(metadata_path.read_text())

        return FileMetadata(
            file_id=file_id,
            file_name=metadata["file_name"],
            content_type=metadata["content_type"],
            size=metadata["size"],
            uploaded_by=metadata.get("uploaded_by"),
            uploaded_at=datetime.fromisoformat(metadata["uploaded_at"]),
            custom_metadata=metadata.get("custom_metadata"),
        )

    def is_available(self) -> bool:
        """Check if local storage is available."""
        return self.base_path.exists() and os.access(self.base_path, os.W_OK)
