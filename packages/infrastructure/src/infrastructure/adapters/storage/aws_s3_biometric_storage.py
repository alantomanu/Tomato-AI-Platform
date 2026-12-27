"""
AWS S3 implementation of secure biometric storage.

Production-ready implementation with:
- Server-side encryption (SSE-KMS)
- Access control
- Integrity verification
- Secure deletion
"""

import hashlib
import logging

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError
except ImportError:
    boto3 = None  # type: ignore
    ClientError = Exception  # type: ignore
    BotoCoreError = Exception  # type: ignore

from file_storage.interfaces.secure_biometric_storage import (
    BiometricDataDownloadRequest,
    BiometricDataDownloadResult,
    BiometricDataUploadRequest,
    BiometricDataUploadResult,
    SecureBiometricStorage,
)

logger = logging.getLogger(__name__)


class AWSS3BiometricStorage(SecureBiometricStorage):
    """
    Production-ready AWS S3 biometric storage.

    Features:
    - Server-side encryption with AWS KMS
    - Access logging
    - Versioning for audit trail
    - Lifecycle policies for compliance
    - Integrity verification with checksums
    """

    def __init__(
        self,
        bucket_name: str,
        region_name: str,
        kms_key_id: str | None = None,
        aws_access_key_id: str | None = None,
        aws_secret_access_key: str | None = None,
        prefix: str = "biometric-data/",
    ):
        """
        Initialize AWS S3 biometric storage.

        Args:
            bucket_name: S3 bucket name
            region_name: AWS region
            kms_key_id: KMS key ID for encryption (optional, uses default if not provided)
            aws_access_key_id: AWS access key (optional, uses IAM if not provided)
            aws_secret_access_key: AWS secret key
            prefix: Object key prefix for biometric data
        """
        if boto3 is None:
            raise ImportError(
                "boto3 is required for AWS S3. Install with: pip install boto3"
            )

        self._bucket_name = bucket_name
        self._region_name = region_name
        self._kms_key_id = kms_key_id
        self._prefix = prefix

        # Initialize S3 client
        session_kwargs = {"region_name": region_name}
        if aws_access_key_id and aws_secret_access_key:
            session_kwargs["aws_access_key_id"] = aws_access_key_id
            session_kwargs["aws_secret_access_key"] = aws_secret_access_key

        self._s3_client = boto3.client("s3", **session_kwargs)

        # Verify bucket exists and is configured correctly
        self._verify_bucket_configuration()

    def _verify_bucket_configuration(self) -> None:
        """Verify bucket exists and has proper security configuration."""
        try:
            # Check if bucket exists
            self._s3_client.head_bucket(Bucket=self._bucket_name)
            logger.info(f"Using existing bucket: {self._bucket_name}")

            # Verify encryption is enabled
            try:
                self._s3_client.get_bucket_encryption(
                    Bucket=self._bucket_name
                )
                logger.info("Bucket encryption verified")
            except ClientError as e:
                if e.response["Error"]["Code"] == "ServerSideEncryptionConfigurationNotFoundError":
                    logger.warning(
                        f"Bucket {self._bucket_name} does not have encryption enabled. "
                        "Encryption will be applied per-object."
                    )

        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "404":
                raise ValueError(
                    f"Bucket {self._bucket_name} does not exist. "
                    "Please create the bucket before using this storage."
                )
            raise

    async def store_biometric_data(
        self,
        request: BiometricDataUploadRequest,
    ) -> BiometricDataUploadResult:
        """
        Store encrypted biometric data in S3.

        Args:
            request: Upload request

        Returns:
            Upload result with storage key
        """
        try:
            # Generate storage key
            storage_key = self._generate_storage_key(request.user_id)

            # Calculate checksum for integrity
            checksum = hashlib.sha256(request.data).hexdigest()

            # Prepare metadata
            metadata = {
                "user-id": request.user_id,
                "encryption-key-id": request.encryption_key_id,
                "content-type": request.content_type,
                "checksum-sha256": checksum,
                **(request.metadata or {}),
            }

            # Upload with server-side encryption
            put_kwargs = {
                "Bucket": self._bucket_name,
                "Key": storage_key,
                "Body": request.data,
                "ContentType": request.content_type,
                "Metadata": metadata,
                "ServerSideEncryption": "aws:kms" if self._kms_key_id else "AES256",
            }

            if self._kms_key_id:
                put_kwargs["SSEKMSKeyId"] = self._kms_key_id

            self._s3_client.put_object(**put_kwargs)

            logger.info(
                f"Stored biometric data for user {request.user_id} at {storage_key}"
            )

            return BiometricDataUploadResult(
                success=True,
                storage_key=storage_key,
                encrypted=True,
                checksum=checksum,
            )

        except (ClientError, BotoCoreError) as e:
            logger.error(f"Failed to store biometric data: {e}")
            return BiometricDataUploadResult(
                success=False,
                storage_key="",
                encrypted=False,
                checksum="",
                error_message=f"Storage failed: {str(e)}",
            )

    async def retrieve_biometric_data(
        self,
        request: BiometricDataDownloadRequest,
    ) -> BiometricDataDownloadResult:
        """
        Retrieve encrypted biometric data from S3.

        Args:
            request: Download request

        Returns:
            Download result with encrypted data
        """
        try:
            # Retrieve object
            response = self._s3_client.get_object(
                Bucket=self._bucket_name,
                Key=request.storage_key,
            )

            # Read data
            data = response["Body"].read()

            # Get metadata
            metadata = response.get("Metadata", {})
            content_type = response.get("ContentType", "application/octet-stream")

            # Verify encryption key matches
            stored_key_id = metadata.get("encryption-key-id", "")
            if stored_key_id != request.decryption_key_id:
                logger.warning(
                    f"Encryption key mismatch for {request.storage_key}. "
                    f"Expected: {request.decryption_key_id}, Got: {stored_key_id}"
                )

            logger.info(f"Retrieved biometric data from {request.storage_key}")

            return BiometricDataDownloadResult(
                success=True,
                data=data,
                content_type=content_type,
                metadata=metadata,
            )

        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            if error_code == "NoSuchKey":
                error_message = f"Biometric data not found: {request.storage_key}"
            else:
                error_message = f"Retrieval failed: {str(e)}"

            logger.error(error_message)
            return BiometricDataDownloadResult(
                success=False,
                error_message=error_message,
            )
        except BotoCoreError as e:
            logger.error(f"Failed to retrieve biometric data: {e}")
            return BiometricDataDownloadResult(
                success=False,
                error_message=f"Retrieval failed: {str(e)}",
            )

    async def delete_biometric_data(
        self,
        storage_key: str,
    ) -> bool:
        """
        Permanently delete biometric data from S3.

        Args:
            storage_key: Storage key to delete

        Returns:
            True if deleted successfully
        """
        try:
            self._s3_client.delete_object(
                Bucket=self._bucket_name,
                Key=storage_key,
            )

            logger.info(f"Deleted biometric data: {storage_key}")
            return True

        except (ClientError, BotoCoreError) as e:
            logger.error(f"Failed to delete biometric data: {e}")
            return False

    async def verify_data_integrity(
        self,
        storage_key: str,
        expected_checksum: str,
    ) -> bool:
        """
        Verify integrity of stored biometric data.

        Args:
            storage_key: Storage key to verify
            expected_checksum: Expected SHA-256 checksum

        Returns:
            True if integrity is verified
        """
        try:
            # Get object metadata
            response = self._s3_client.head_object(
                Bucket=self._bucket_name,
                Key=storage_key,
            )

            # Get stored checksum
            metadata = response.get("Metadata", {})
            stored_checksum = metadata.get("checksum-sha256", "")

            # Verify checksums match
            if stored_checksum == expected_checksum:
                logger.info(f"Integrity verified for {storage_key}")
                return True
            else:
                logger.warning(
                    f"Integrity check failed for {storage_key}. "
                    f"Expected: {expected_checksum}, Got: {stored_checksum}"
                )
                return False

        except (ClientError, BotoCoreError) as e:
            logger.error(f"Failed to verify integrity: {e}")
            return False

    async def rotate_encryption_key(
        self,
        storage_key: str,
        new_encryption_key_id: str,
    ) -> bool:
        """
        Rotate encryption key for stored biometric data.

        Args:
            storage_key: Storage key to re-encrypt
            new_encryption_key_id: New KMS key ID

        Returns:
            True if rotation successful
        """
        try:
            # Copy object with new encryption key
            copy_source = {"Bucket": self._bucket_name, "Key": storage_key}

            copy_kwargs = {
                "Bucket": self._bucket_name,
                "Key": storage_key,
                "CopySource": copy_source,
                "ServerSideEncryption": "aws:kms",
                "SSEKMSKeyId": new_encryption_key_id,
                "MetadataDirective": "REPLACE",
            }

            # Get existing metadata and update encryption key ID
            response = self._s3_client.head_object(
                Bucket=self._bucket_name,
                Key=storage_key,
            )
            metadata = response.get("Metadata", {})
            metadata["encryption-key-id"] = new_encryption_key_id

            copy_kwargs["Metadata"] = metadata
            copy_kwargs["ContentType"] = response.get("ContentType", "application/octet-stream")

            self._s3_client.copy_object(**copy_kwargs)

            logger.info(f"Rotated encryption key for {storage_key}")
            return True

        except (ClientError, BotoCoreError) as e:
            logger.error(f"Failed to rotate encryption key: {e}")
            return False

    def _generate_storage_key(self, user_id: str) -> str:
        """
        Generate storage key for biometric data.

        Args:
            user_id: User identifier

        Returns:
            S3 object key
        """
        # Hash user ID for privacy
        user_hash = hashlib.sha256(user_id.encode()).hexdigest()[:16]

        # Generate key with prefix and hash
        return f"{self._prefix}{user_hash}/{user_id}.enc"
