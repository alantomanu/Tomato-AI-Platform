"""
Facial Recognition Service Interface

Provider-agnostic interface for facial recognition and identity verification.
CRITICAL: This interface must NOT import any provider-specific SDKs.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class FacialEnrollmentRequest:
    """Request for enrolling a facial identity."""

    user_id: str
    image_data: bytes
    image_format: str
    metadata: dict[str, str] | None = None


@dataclass
class FacialEnrollmentResult:
    """Result of facial identity enrollment."""

    success: bool
    biometric_reference_id: str
    quality_score: float
    confidence_score: float
    error_message: str | None = None
    metadata: dict[str, str] | None = None


@dataclass
class FacialVerificationRequest:
    """Request for verifying facial identity."""

    user_id: str
    biometric_reference_id: str
    image_data: bytes
    image_format: str
    require_liveness: bool = True
    require_anti_spoof: bool = True
    metadata: dict[str, str] | None = None
    #: Base64-encoded float32 little-endian bytes of enrolled face template (local embedding path).
    reference_face_embedding_b64: str | None = None


@dataclass
class LivenessDetectionResult:
    """Result of liveness detection."""

    passed: bool
    score: float
    confidence: float
    indicators: dict[str, bool]
    error_message: str | None = None


@dataclass
class AntiSpoofResult:
    """Result of anti-spoofing analysis."""

    passed: bool
    spoof_detected: bool
    confidence: float
    signals: dict[str, bool]
    spoof_type: str | None = None


@dataclass
class FacialVerificationResult:
    """Result of facial identity verification."""

    success: bool
    matched: bool
    confidence_score: float
    liveness_result: LivenessDetectionResult | None = None
    anti_spoof_result: AntiSpoofResult | None = None
    quality_score: float = 0.0
    error_message: str | None = None
    metadata: dict[str, str] | None = None


@dataclass
class FacialIdentificationResult:
    """Result of 1:N identification against enrolled faces (e.g. passwordless login)."""

    identified: bool
    user_id: str | None = None
    confidence_score: float = 0.0
    quality_score: float = 0.0
    error_message: str | None = None


class FacialRecognitionService(ABC):
    """
    Interface for facial recognition and identity verification.

    This interface defines capabilities for:
    - Enrolling facial identities
    - Verifying identity with facial biometrics
    - Liveness detection
    - Anti-spoofing checks

    Implementations can use AWS Rekognition, Azure Face API,
    FaceNet, or custom models.
    """

    @abstractmethod
    async def enroll_facial_identity(
        self,
        request: FacialEnrollmentRequest,
    ) -> FacialEnrollmentResult:
        """
        Enroll a facial identity for a user.

        This captures and stores biometric reference data for future verification.

        Business rules:
        - Image quality must meet minimum threshold
        - Face must be clearly visible
        - Only one face should be detected
        - Biometric reference is securely stored

        Args:
            request: Enrollment request with image data

        Returns:
            Enrollment result with biometric reference ID
        """
        ...

    @abstractmethod
    async def verify_facial_identity(
        self,
        request: FacialVerificationRequest,
    ) -> FacialVerificationResult:
        """
        Verify a facial identity against stored reference.

        This compares a presented face against the enrolled biometric reference.

        Business rules:
        - Liveness detection is required (prevent photo/video attacks)
        - Anti-spoofing checks are required
        - Confidence score must meet threshold
        - Failed attempts are logged

        Args:
            request: Verification request with image data

        Returns:
            Verification result with match status and scores
        """
        ...

    @abstractmethod
    async def identify_enrolled_user(
        self,
        image_data: bytes,
        image_format: str,
        metadata: dict[str, str] | None = None,
    ) -> FacialIdentificationResult:
        """
        Identify which enrolled user (if any) matches the probe image.

        Used for face-only sign-in: search the biometric collection, apply the same
        quality and liveness gates as verification, and return the platform user id
        (e.g. ExternalImageId from the collection) when confident.
        """
        ...

    @abstractmethod
    async def detect_liveness(
        self,
        image_data: bytes,
        image_format: str,
    ) -> LivenessDetectionResult:
        """
        Detect liveness in a facial image.

        Business rule: Must detect real presence vs presentation attacks.

        Args:
            image_data: Image data
            image_format: Image format (e.g., "jpeg", "png")

        Returns:
            Liveness detection result
        """
        ...

    @abstractmethod
    async def detect_spoofing(
        self,
        image_data: bytes,
        image_format: str,
    ) -> AntiSpoofResult:
        """
        Detect spoofing attempts in facial image.

        Detects:
        - Printed photos
        - Digital displays (screens)
        - Video replays
        - 3D masks

        Args:
            image_data: Image data
            image_format: Image format

        Returns:
            Anti-spoof detection result
        """
        ...

    @abstractmethod
    async def assess_image_quality(
        self,
        image_data: bytes,
        image_format: str,
    ) -> float:
        """
        Assess quality of facial image.

        Business rule: Low-quality images should be rejected early.

        Args:
            image_data: Image data
            image_format: Image format

        Returns:
            Quality score (0.0 to 1.0)
        """
        ...

    @abstractmethod
    async def delete_biometric_reference(
        self,
        biometric_reference_id: str,
    ) -> bool:
        """
        Delete stored biometric reference.

        Business rule: Users have right to deletion of biometric data.

        Args:
            biometric_reference_id: Reference ID to delete

        Returns:
            True if deleted successfully
        """
        ...


__all__ = [
    "FacialRecognitionService",
    "FacialEnrollmentRequest",
    "FacialEnrollmentResult",
    "FacialVerificationRequest",
    "FacialVerificationResult",
    "FacialIdentificationResult",
    "LivenessDetectionResult",
    "AntiSpoofResult",
]
