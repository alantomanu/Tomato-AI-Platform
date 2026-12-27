"""Gemini embeddings and a deterministic fake embedder for tests."""

from __future__ import annotations

import hashlib
import math
from typing import Any

import httpx
from application.tomato.ports import ProviderError

from infrastructure.database.tomato_models import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL_NAME


class FakeEmbeddingClient:
    async def embed(self, text: str, timeout_seconds: float) -> list[float]:
        del timeout_seconds
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        values: list[float] = []
        seed = digest
        while len(values) < EMBEDDING_DIMENSIONS:
            seed = hashlib.sha256(seed).digest()
            values.extend(((byte / 255.0) * 2) - 1 for byte in seed)
        vector = values[:EMBEDDING_DIMENSIONS]
        norm = math.sqrt(sum(item * item for item in vector)) or 1.0
        return [item / norm for item in vector]


class GeminiEmbeddingClient:
    def __init__(
        self,
        api_key: str,
        *,
        model: str = EMBEDDING_MODEL_NAME,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")

    async def embed(self, text: str, timeout_seconds: float) -> list[float]:
        timeout = httpx.Timeout(timeout_seconds)
        headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}
        payload: dict[str, Any] = {"content": {"parts": [{"text": text[:8000]}]}}
        url = f"{self._base_url}/models/{self._model}:embedContent"
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                response = await client.post(url, json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                raise ProviderError("timeout", "Embedding timed out", retryable=True) from exc
            except httpx.RequestError as exc:
                raise ProviderError("unavailable", "Embedding unavailable", retryable=True) from exc
        if response.status_code >= 400:
            raise ProviderError("unavailable", "Embedding provider rejected the request")
        values = ((response.json().get("embedding") or {}).get("values")) or []
        if len(values) != EMBEDDING_DIMENSIONS:
            raise ProviderError("unavailable", "Embedding dimension mismatch")
        return [float(item) for item in values]
