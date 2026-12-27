"""Deterministic routing candidate selection."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class RoutingCandidate:
    model_id: str
    provider_slug: str
    model_name: str
    priority: int
    input_price_per_million: Decimal
    output_price_per_million: Decimal
    quality_rank: int
    latency_rank: int
    is_streaming_supported: bool
    is_tools_supported: bool
    is_enabled: bool
    provider_status: str
    model_status: str
    is_json_mode_supported: bool = True
    has_pricing: bool = True
    is_embeddings_supported: bool = False


def select_routing_candidates(
    candidates: list[RoutingCandidate],
    *,
    strategy: str,
    require_streaming: bool,
    require_tools: bool,
    require_json_mode: bool = False,
) -> list[RoutingCandidate]:
    """Filter eligible models and order them by the team's routing strategy."""
    eligible = [
        candidate
        for candidate in candidates
        if candidate.is_enabled
        and candidate.provider_status == "active"
        and candidate.model_status == "active"
        and (candidate.is_streaming_supported or not require_streaming)
        and (candidate.is_tools_supported or not require_tools)
        and (candidate.is_json_mode_supported or not require_json_mode)
        and not candidate.is_embeddings_supported
    ]
    if strategy == "cheapest":
        eligible.sort(
            key=lambda item: (
                0 if item.has_pricing else 1,
                item.input_price_per_million + item.output_price_per_million,
                item.priority,
                item.model_name,
            )
        )
    elif strategy == "fastest":
        eligible.sort(key=lambda item: (item.latency_rank, item.priority, item.model_name))
    else:
        eligible.sort(key=lambda item: (-item.quality_rank, item.priority, item.model_name))
    return eligible
