"""S3-compatible portrait blob store (implements :class:`file_storage.interfaces.portrait_object_store.PortraitObjectStore`)."""

from __future__ import annotations

import logging
from typing import Any, Protocol

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class _PortraitStorageSettings(Protocol):
    portrait_storage_enabled: bool
    portrait_storage_endpoint_url: str | None
    portrait_storage_access_key: str
    portrait_storage_secret_key: str
    portrait_storage_bucket: str
    portrait_storage_region: str
    portrait_storage_use_sse_s3: bool


class PortraitRegistrationBootstrapSettings(_PortraitStorageSettings, Protocol):
    """Settings needed to load/decrypt registration portraits for face-login bootstrap."""

    portrait_encryption_fernet_key: str


class PortraitS3ObjectStore:
    """Minimal put/copy/delete/get for portrait keys (optional SSE-S3; blobs are Fernet-encrypted by the API)."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        region: str,
        use_sse_s3: bool = True,
    ) -> None:
        self._bucket = bucket
        self._use_sse_s3 = use_sse_s3
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )

    def ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
            return
        except ClientError:
            pass
        try:
            self._client.create_bucket(Bucket=self._bucket)
            logger.info("Created bucket %s", self._bucket)
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code", "")
            if code not in ("BucketAlreadyOwnedByYou", "BucketAlreadyExists"):
                logger.exception("Could not create bucket %s", self._bucket)
                raise

    def put_object(
        self,
        key: str,
        body: bytes,
        *,
        metadata: dict[str, str] | None = None,
    ) -> None:
        extra: dict[str, Any] = {
            "Bucket": self._bucket,
            "Key": key,
            "Body": body,
            "ContentType": "application/octet-stream",
        }
        if self._use_sse_s3:
            extra["ServerSideEncryption"] = "AES256"
        if metadata:
            extra["Metadata"] = {k: str(v) for k, v in metadata.items()}
        self._client.put_object(**extra)

    def copy_object(self, source_key: str, dest_key: str) -> None:
        extra: dict[str, Any] = {
            "Bucket": self._bucket,
            "CopySource": {"Bucket": self._bucket, "Key": source_key},
            "Key": dest_key,
            "MetadataDirective": "COPY",
        }
        if self._use_sse_s3:
            extra["ServerSideEncryption"] = "AES256"
        self._client.copy_object(**extra)

    def delete_object(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def get_object(self, key: str) -> bytes:
        resp = self._client.get_object(Bucket=self._bucket, Key=key)
        return resp["Body"].read()


def portrait_object_store_from_settings(settings: _PortraitStorageSettings) -> PortraitS3ObjectStore:
    if not settings.portrait_storage_enabled:
        raise RuntimeError("portrait storage is not enabled")
    endpoint = (settings.portrait_storage_endpoint_url or "").strip()
    if not endpoint:
        raise ValueError("portrait_storage_endpoint_url is required")
    return PortraitS3ObjectStore(
        endpoint_url=endpoint,
        access_key=settings.portrait_storage_access_key,
        secret_key=settings.portrait_storage_secret_key,
        bucket=settings.portrait_storage_bucket,
        region=settings.portrait_storage_region,
        use_sse_s3=settings.portrait_storage_use_sse_s3,
    )
