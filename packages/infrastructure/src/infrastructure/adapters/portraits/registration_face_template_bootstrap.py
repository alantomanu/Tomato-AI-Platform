"""Create face-login embedding from the encrypted registration portrait after accept-invitation."""

from __future__ import annotations

import asyncio
import logging
import secrets
import uuid
from datetime import UTC, datetime

from ai_services.interfaces.facial_recognition import FacialEnrollmentRequest
from domain.entities.facial_identity import FacialIdentityId
from domain.rules.identity_verification_rules import IdentityVerificationRules
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.adapters.facial_recognition.local_embedding_facial_recognition_service import (
    LocalEmbeddingFacialRecognitionService,
)
from infrastructure.adapters.portraits.portrait_crypto import portrait_fernet
from infrastructure.adapters.portraits.portrait_s3_object_store import (
    PortraitRegistrationBootstrapSettings,
    portrait_object_store_from_settings,
)
from infrastructure.database.models import DbFacialIdentityProfile

logger = logging.getLogger(__name__)


async def bootstrap_face_login_template_from_registration_portrait(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    registration_portrait_object_key: str,
    settings: PortraitRegistrationBootstrapSettings,
) -> bool:
    """
    If the user has no facial identity row yet, load the registration JPEG, compute an embedding,
    and persist ``facial_identity_profiles`` so ``POST /auth/login/facial`` can match them.

    Uses the shared application ``Base`` / ORM models from ``infrastructure.database`` so foreign
    keys resolve in the API worker session.

    Failures are logged; registration already succeeded — this must not raise to the client.
    """
    if not registration_portrait_object_key.strip():
        return False
    if not settings.portrait_storage_enabled:
        return False

    existing = await db.scalar(
        select(DbFacialIdentityProfile).where(DbFacialIdentityProfile.user_id == user_id),
    )
    if existing is not None:
        return False

    try:
        store = portrait_object_store_from_settings(settings)
    except Exception:
        logger.exception("portrait store not available for face template bootstrap")
        return False

    def _load_and_decrypt() -> bytes:
        encrypted = store.get_object(registration_portrait_object_key)
        fernet = portrait_fernet(settings.portrait_encryption_fernet_key)
        return fernet.decrypt(encrypted)

    try:
        image_bytes = await asyncio.to_thread(_load_and_decrypt)
    except Exception:
        logger.exception("could not load or decrypt registration portrait for face template")
        return False

    recognition = LocalEmbeddingFacialRecognitionService(facial_identity_repository=None)
    enroll_req = FacialEnrollmentRequest(
        user_id=str(user_id),
        image_data=image_bytes,
        image_format="jpeg",
        metadata={"source": "registration_portrait"},
    )
    try:
        enrollment = await recognition.enroll_facial_identity(enroll_req)
    except Exception:
        logger.exception("InsightFace enrollment failed for registration portrait")
        return False

    if not enrollment.success or not enrollment.metadata:
        logger.warning(
            "face-login template not created from registration portrait: %s",
            enrollment.error_message or "unknown",
        )
        return False

    try:
        IdentityVerificationRules.validate_enrollment_quality(enrollment.quality_score)
    except ValueError as e:
        logger.warning("registration portrait quality too low for auto face-login: %s", e)
        return False

    profile_id = FacialIdentityId(f"fid_{secrets.token_urlsafe(16)}")
    meta: dict[str, str] = {
        "biometric_reference_id": enrollment.biometric_reference_id,
        "confidence_score": str(enrollment.confidence_score),
        "enrollment_source": "registration_portrait",
    }
    for key, value in enrollment.metadata.items():
        meta[str(key)] = str(value) if value is not None else ""

    enrolled_at = datetime.now(UTC).replace(tzinfo=None)
    row = DbFacialIdentityProfile(
        id=str(profile_id),
        user_id=user_id,
        status="active",
        biometric_storage_key=registration_portrait_object_key,
        enrollment_quality_score=enrollment.quality_score,
        enrolled_at=enrolled_at,
        metadata_=meta,
    )
    try:
        db.add(row)
        await db.commit()
    except Exception:
        await db.rollback()
        logger.exception("could not persist facial identity profile from registration portrait")
        return False

    logger.info("face-login template bootstrapped from registration portrait user_id=%s", user_id)
    return True
