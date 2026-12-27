"""Document text extraction boundary for admin-authored source documents."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ExtractedDocumentText:
    text: str
    extraction_method: str
    source_content_type: str
    warning: str | None = None


class DocumentTextExtractionError(Exception):
    """Base error for document text extraction failures."""


class UnsupportedDocumentTypeError(DocumentTextExtractionError):
    """Raised when a file type cannot be extracted by the configured pipeline."""


class DocumentTextExtractionUnavailableError(DocumentTextExtractionError):
    """Raised when an external extraction provider is required but not configured."""


class DocumentTextExtractionFailedError(DocumentTextExtractionError):
    """Raised when extraction was attempted but failed."""


class DocumentTextExtractor(Protocol):
    async def extract_text(
        self,
        *,
        file_name: str,
        content_type: str,
        content: bytes,
    ) -> ExtractedDocumentText: ...
