"""Encrypted registration portrait storage and face-login bootstrap."""

from infrastructure.adapters.portraits.portrait_crypto import (
    encrypt_portrait_bytes,
    portrait_fernet,
)
from infrastructure.adapters.portraits.portrait_s3_object_store import (
    PortraitRegistrationBootstrapSettings,
    PortraitS3ObjectStore,
    portrait_object_store_from_settings,
)
from infrastructure.adapters.portraits.registration_face_template_bootstrap import (
    bootstrap_face_login_template_from_registration_portrait,
)

S3PortraitStore = PortraitS3ObjectStore
portrait_store_from_settings = portrait_object_store_from_settings

__all__ = [
    "PortraitRegistrationBootstrapSettings",
    "PortraitS3ObjectStore",
    "S3PortraitStore",
    "bootstrap_face_login_template_from_registration_portrait",
    "encrypt_portrait_bytes",
    "portrait_fernet",
    "portrait_object_store_from_settings",
    "portrait_store_from_settings",
]
