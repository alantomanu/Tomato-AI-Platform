"""Tomato gateway domain: teams, keys, routing, and chat invariants."""

from domain.tomato.api_keys import API_KEY_PREFIX, api_key_prefix, generate_raw_api_key
from domain.tomato.chat import ChatMessage, ChatRequest, validate_chat_request
from domain.tomato.circuit_breaker import CircuitBreaker, CircuitState
from domain.tomato.errors import TomatoAuthenticationError, TomatoDomainError, TomatoValidationError
from domain.tomato.guardrails import (
    contains_blocked_topic,
    extract_json_schema,
    interpolate_prompt,
    parse_json_output,
    redact_pii,
    validate_json_schema,
)
from domain.tomato.reasoning import strip_reasoning_text, visible_output_tokens
from domain.tomato.refund import MockOrder, check_refund_eligibility
from domain.tomato.routing import RoutingCandidate, select_routing_candidates

__all__ = [
    "API_KEY_PREFIX",
    "ChatMessage",
    "ChatRequest",
    "contains_blocked_topic",
    "extract_json_schema",
    "interpolate_prompt",
    "parse_json_output",
    "redact_pii",
    "validate_json_schema",
    "CircuitBreaker",
    "CircuitState",
    "MockOrder",
    "RoutingCandidate",
    "TomatoAuthenticationError",
    "TomatoDomainError",
    "TomatoValidationError",
    "api_key_prefix",
    "check_refund_eligibility",
    "generate_raw_api_key",
    "select_routing_candidates",
    "strip_reasoning_text",
    "validate_chat_request",
    "visible_output_tokens",
]
