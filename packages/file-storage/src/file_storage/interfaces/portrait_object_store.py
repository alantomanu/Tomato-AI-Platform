"""Gateway contract for encrypted portrait blobs in object storage (S3-compatible)."""

from __future__ import annotations

from typing import Protocol


class PortraitObjectStore(Protocol):
    """Put/copy/delete/get opaque keys (blobs are encrypted by the caller, e.g. Fernet)."""

    def ensure_bucket(self) -> None: ...

    def put_object(
        self,
        key: str,
        body: bytes,
        *,
        metadata: dict[str, str] | None = None,
    ) -> None: ...

    def copy_object(self, source_key: str, dest_key: str) -> None: ...

    def delete_object(self, key: str) -> None: ...

    def get_object(self, key: str) -> bytes: ...
