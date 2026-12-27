"""Agreed Gemini, Groq, and embedding catalogue rows with free-tier limits."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class SeededCatalogueModel:
    provider_slug: str
    model_name: str
    display_name: str
    is_streaming_supported: bool
    is_tools_supported: bool
    is_json_mode_supported: bool
    is_embeddings_supported: bool
    quality_rank: int
    latency_rank: int
    input_price_per_million: Decimal
    output_price_per_million: Decimal
    requests_per_minute: int
    requests_per_day: int
    tokens_per_minute: int


def _chat(
    *,
    provider_slug: str,
    model_name: str,
    display_name: str,
    quality_rank: int,
    latency_rank: int,
    input_price: str,
    output_price: str,
    rpm: int,
    rpd: int,
    tpm: int,
) -> SeededCatalogueModel:
    return SeededCatalogueModel(
        provider_slug=provider_slug,
        model_name=model_name,
        display_name=display_name,
        is_streaming_supported=True,
        is_tools_supported=True,
        is_json_mode_supported=True,
        is_embeddings_supported=False,
        quality_rank=quality_rank,
        latency_rank=latency_rank,
        input_price_per_million=Decimal(input_price),
        output_price_per_million=Decimal(output_price),
        requests_per_minute=rpm,
        requests_per_day=rpd,
        tokens_per_minute=tpm,
    )


SEEDED_CATALOGUE: tuple[SeededCatalogueModel, ...] = (
    _chat(
        provider_slug="gemini",
        model_name="gemini-3.5-flash-lite",
        display_name="Gemini 3.5 Flash Lite",
        quality_rank=62,
        latency_rank=18,
        input_price="0.04",
        output_price="0.16",
        rpm=15,
        rpd=500,
        tpm=250_000,
    ),
    _chat(
        provider_slug="gemini",
        model_name="gemini-3.1-flash-lite",
        display_name="Gemini 3.1 Flash Lite",
        quality_rank=60,
        latency_rank=20,
        input_price="0.04",
        output_price="0.16",
        rpm=15,
        rpd=500,
        tpm=250_000,
    ),
    _chat(
        provider_slug="gemini",
        model_name="gemini-2.5-flash-lite",
        display_name="Gemini 2.5 Flash Lite",
        quality_rank=55,
        latency_rank=22,
        input_price="0.03",
        output_price="0.12",
        rpm=10,
        rpd=20,
        tpm=250_000,
    ),
    _chat(
        provider_slug="gemini",
        model_name="gemini-3.8-flash",
        display_name="Gemini 3.8 Flash",
        quality_rank=84,
        latency_rank=38,
        input_price="0.11",
        output_price="0.44",
        rpm=5,
        rpd=20,
        tpm=250_000,
    ),
    _chat(
        provider_slug="gemini",
        model_name="gemini-3.6-flash",
        display_name="Gemini 3.6 Flash",
        quality_rank=80,
        latency_rank=40,
        input_price="0.10",
        output_price="0.40",
        rpm=5,
        rpd=20,
        tpm=250_000,
    ),
    _chat(
        provider_slug="gemini",
        model_name="gemini-3-flash-preview",
        display_name="Gemini 3 Flash",
        quality_rank=78,
        latency_rank=42,
        input_price="0.09",
        output_price="0.36",
        rpm=5,
        rpd=20,
        tpm=250_000,
    ),
    _chat(
        provider_slug="gemini",
        model_name="gemini-helium",
        display_name="Gemini Helium",
        quality_rank=90,
        latency_rank=35,
        input_price="0.13",
        output_price="0.52",
        rpm=5,
        rpd=20,
        tpm=250_000,
    ),
    _chat(
        provider_slug="gemini",
        model_name="gemini-4-hydrogen",
        display_name="Gemini 4 Hydrogen",
        quality_rank=92,
        latency_rank=36,
        input_price="0.15",
        output_price="0.60",
        rpm=5,
        rpd=20,
        tpm=250_000,
    ),
    _chat(
        provider_slug="gemini",
        model_name="gemma-4-26b-a4b-it",
        display_name="Gemma 4 26B",
        quality_rank=58,
        latency_rank=16,
        input_price="0.02",
        output_price="0.06",
        rpm=30,
        rpd=14_400,
        tpm=16_000,
    ),
    _chat(
        provider_slug="gemini",
        model_name="gemma-4-31b-it",
        display_name="Gemma 4 31B",
        quality_rank=64,
        latency_rank=18,
        input_price="0.03",
        output_price="0.08",
        rpm=30,
        rpd=14_400,
        tpm=16_000,
    ),
    _chat(
        provider_slug="groq",
        model_name="openai/gpt-oss-20b",
        display_name="GPT OSS 20B",
        quality_rank=70,
        latency_rank=10,
        input_price="0.05",
        output_price="0.08",
        rpm=10,
        rpd=100,
        tpm=8_000,
    ),
    _chat(
        provider_slug="groq",
        model_name="openai/gpt-oss-120b",
        display_name="GPT OSS 120B",
        quality_rank=86,
        latency_rank=14,
        input_price="0.15",
        output_price="0.20",
        rpm=10,
        rpd=100,
        tpm=8_000,
    ),
    _chat(
        provider_slug="groq",
        model_name="qwen/qwen3.8-27b",
        display_name="Qwen 3.8 27B",
        quality_rank=76,
        latency_rank=12,
        input_price="0.08",
        output_price="0.10",
        rpm=10,
        rpd=100,
        tpm=8_000,
    ),
    SeededCatalogueModel(
        provider_slug="gemini",
        model_name="gemini-embedding-2",
        display_name="Gemini Embedding 2",
        is_streaming_supported=False,
        is_tools_supported=False,
        is_json_mode_supported=False,
        is_embeddings_supported=True,
        quality_rank=50,
        latency_rank=50,
        input_price_per_million=Decimal("0.00"),
        output_price_per_million=Decimal("0.00"),
        requests_per_minute=100,
        requests_per_day=1_000,
        tokens_per_minute=30_000,
    ),
)

LEGACY_DEFAULT_RANKS = {
    "gemini": (80, 40),
    "groq": (70, 10),
}
LEGACY_DEFAULT_PRICES = {
    "gemini": (Decimal("0.10"), Decimal("0.40")),
    "groq": (Decimal("0.05"), Decimal("0.08")),
}
GENERIC_DISPLAY_NAMES = frozenset({"Gemini chat", "Groq chat"})
RETIRED_MODEL_NAMES = frozenset(
    {
        "gemini-2.0-flash",
        "llama-3.3-70b-versatile",
    }
)
