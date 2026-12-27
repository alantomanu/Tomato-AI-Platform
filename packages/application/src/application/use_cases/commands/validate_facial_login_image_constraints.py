"""Multipart face-capture constraints for facial login (shared with HTTP presentation)."""

from __future__ import annotations

_MAX_IMAGE_BYTES = 10 * 1024 * 1024


class ValidateFacialLoginImageConstraintsUseCase:
    """Reject non-images and oversize uploads before biometric identification."""

    def execute(self, *, image_data: bytes, content_type: str | None) -> None:
        if not content_type or not content_type.strip().lower().startswith("image/"):
            raise ValueError("facial_login_invalid_image_format")
        if len(image_data) > _MAX_IMAGE_BYTES:
            raise ValueError("facial_login_image_too_large")
