"""Shared Gemini/Groq adapters for worker eval and shadow jobs."""

from __future__ import annotations

import os
from typing import Any

from infrastructure.tomato.providers import FakeChatProvider, GeminiChatProvider, GroqChatProvider


def _fake_providers_enabled() -> bool:
    return (os.getenv("TOMATO_USE_FAKE_PROVIDERS") or "").lower() in {"1", "true", "yes"}


def tomato_gemini_api_key() -> str:
    return (os.getenv("GEMINI_API_KEY") or os.getenv("API_GEMINI_API_KEY") or "").strip()


def tomato_groq_api_key() -> str:
    return (os.getenv("GROQ_API_KEY") or os.getenv("API_GROQ_API_KEY") or "").strip()


def load_tomato_provider_adapters(
    *,
    fake_gemini_content: str = "ok",
    fake_groq_content: str = "ok",
) -> dict[str, Any]:
    if _fake_providers_enabled():
        return {
            "gemini": FakeChatProvider("gemini", content=fake_gemini_content),
            "groq": FakeChatProvider("groq", content=fake_groq_content),
        }
    adapters: dict[str, Any] = {}
    gemini = tomato_gemini_api_key()
    groq = tomato_groq_api_key()
    if gemini:
        adapters["gemini"] = GeminiChatProvider(gemini)
    if groq:
        adapters["groq"] = GroqChatProvider(groq)
    return adapters
