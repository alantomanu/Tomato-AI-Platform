"""
AI Services gateway package: interfaces and models only (no vendor SDKs here).
"""

from ai_services.interfaces import (
    AntiSpoofResult,
    FacialEnrollmentRequest,
    FacialEnrollmentResult,
    FacialIdentificationResult,
    FacialRecognitionService,
    FacialVerificationRequest,
    FacialVerificationResult,
    LivenessDetectionResult,
    LLMService,
)
from ai_services.models import PromptRequest, PromptResponse

__version__ = "0.1.0"

__all__ = [
    "LLMService",
    "PromptRequest",
    "PromptResponse",
    "FacialRecognitionService",
    "FacialEnrollmentRequest",
    "FacialEnrollmentResult",
    "FacialVerificationRequest",
    "FacialVerificationResult",
    "FacialIdentificationResult",
    "LivenessDetectionResult",
    "AntiSpoofResult",
]
