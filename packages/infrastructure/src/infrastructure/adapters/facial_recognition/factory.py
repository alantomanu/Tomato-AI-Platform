"""Factory for local embedding-based facial recognition (composition / routes)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ai_services.interfaces.facial_recognition import FacialRecognitionService

from infrastructure.adapters.facial_recognition.local_embedding_facial_recognition_service import (
    LocalEmbeddingFacialRecognitionService,
)

if TYPE_CHECKING:
    from domain.repositories.facial_identity_repository import FacialIdentityRepository


def build_local_facial_recognition_service(
    *,
    match_threshold: float,
    facial_identity_repository: FacialIdentityRepository | None = None,
) -> FacialRecognitionService:
    """Face enroll / verify / 1:N login using InsightFace embeddings (no cloud Rekognition)."""
    return LocalEmbeddingFacialRecognitionService(
        facial_identity_repository=facial_identity_repository,
        match_threshold=match_threshold,
    )
