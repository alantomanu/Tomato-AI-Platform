"""
Secure Biometric Storage Interface

Provider-agnostic interface for securely storing and retrieving biometric data.
CRITICAL: All biometric data must be encrypted at rest and in transit.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class BiometricDataUploadRequest:
    """Request for uploading encrypted biometric data."""

    user_id: str
    data: bytes
    encryption_key_id: str
    content_type: str
    metadata: dict[str, str] | None = None


@dataclass
class BiometricDataUploadResult:
    """Result of biometric data upload."""

    success: bool
    storage_key: str
    encrypted: bool
    checksum: str
    error_message: str | None = None


@dataclass
class BiometricDataDownloadRequest:
    """Request for downloading encrypted biometric data."""

    storage_key: str
    decryption_key_id: str


@dataclass
class BiometricDataDownloadResult:
    """Result of biometric data download."""

    success: bool
    data: bytes | None = None
    content_type: str | None = None
    metadata: dict[str, str] | None = None
    error_message: str | None = None


class SecureBiometricStorage(ABC):
    """
    Interface for secure storage of biometric data.

    This interface ensures:
    - Encryption at rest
    - Encryption in transit
    - Access control
    - Audit logging
    - Secure deletion

    Implementations can use AWS S3 with KMS, Azure Blob Storage with Key Vault,
    or custom encrypted storage solutions.
    """

    @abstractmethod
    async def store_biometric_data(
        self,
        request: BiometricDataUploadRequest,
    ) -> BiometricDataUploadResult:
        """
        Store encrypted biometric data securely.

        Business rules:
        - Data must be encrypted before storage
        - Storage key must be unique
        - Access must be restricted
        - Operation must be auditable

        Args:
            request: Upload request with encrypted data

        Returns:
            Upload result with storage key
        """
        ...

    @abstractmethod
    async def retrieve_biometric_data(
        self,
        request: BiometricDataDownloadRequest,
    ) -> BiometricDataDownloadResult:
        """
        Retrieve encrypted biometric data securely.

        Business rules:
        - Access must be authorized
        - Data must remain encrypted in transit
        - Access must be audited

        Args:
            request: Download request with storage key

        Returns:
            Download result with encrypted data
        """
        ...

    @abstractmethod
    async def delete_biometric_data(
        self,
        storage_key: str,
    ) -> bool:
        """
        Permanently delete biometric data.

        Business rule: Deletion must be complete and irreversible.

        Args:
            storage_key: Storage key to delete

        Returns:
            True if deleted successfully
        """
        ...

    @abstractmethod
    async def verify_data_integrity(
        self,
        storage_key: str,
        expected_checksum: str,
    ) -> bool:
        """
        Verify integrity of stored biometric data.

        Args:
            storage_key: Storage key to verify
            expected_checksum: Expected checksum value

        Returns:
            True if integrity is verified
        """
        ...

    @abstractmethod
    async def rotate_encryption_key(
        self,
        storage_key: str,
        new_encryption_key_id: str,
    ) -> bool:
        """
        Rotate encryption key for stored biometric data.

        Business rule: Encryption keys should be rotated periodically.

        Args:
            storage_key: Storage key to re-encrypt
            new_encryption_key_id: New encryption key ID

        Returns:
            True if rotation successful
        """
        ...


__all__ = [
    "SecureBiometricStorage",
    "BiometricDataUploadRequest",
    "BiometricDataUploadResult",
    "BiometricDataDownloadRequest",
    "BiometricDataDownloadResult",
]
