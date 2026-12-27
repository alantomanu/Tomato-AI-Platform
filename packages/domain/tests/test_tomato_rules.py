"""Tomato domain routing, circuit breaker, and refund rules."""

from decimal import Decimal

from domain.tomato.circuit_breaker import CircuitBreaker, CircuitState
from domain.tomato.refund import MockOrder, check_refund_eligibility
from domain.tomato.routing import RoutingCandidate, select_routing_candidates


def _candidate(**overrides: object) -> RoutingCandidate:
    values = {
        "model_id": "m1",
        "provider_slug": "groq",
        "model_name": "fast",
        "priority": 1,
        "input_price_per_million": Decimal("0.05"),
        "output_price_per_million": Decimal("0.08"),
        "quality_rank": 70,
        "latency_rank": 10,
        "is_streaming_supported": True,
        "is_tools_supported": True,
        "is_enabled": True,
        "provider_status": "active",
        "model_status": "active",
    }
    values.update(overrides)
    return RoutingCandidate(**values)  # type: ignore[arg-type]


def test_cheapest_orders_lower_price_first() -> None:
    cheap = _candidate(model_id="cheap", input_price_per_million=Decimal("0.01"))
    expensive = _candidate(
        model_id="pricey",
        provider_slug="gemini",
        input_price_per_million=Decimal("1.00"),
        output_price_per_million=Decimal("2.00"),
    )
    ranked = select_routing_candidates(
        [expensive, cheap],
        strategy="cheapest",
        require_streaming=False,
        require_tools=False,
    )
    assert [item.model_id for item in ranked] == ["cheap", "pricey"]


def test_cheapest_puts_unpriced_models_last() -> None:
    unpriced = _candidate(
        model_id="unpriced",
        has_pricing=False,
        input_price_per_million=Decimal("0"),
        output_price_per_million=Decimal("0"),
    )
    priced = _candidate(model_id="priced", input_price_per_million=Decimal("0.20"))
    ranked = select_routing_candidates(
        [unpriced, priced],
        strategy="cheapest",
        require_streaming=False,
        require_tools=False,
    )
    assert [item.model_id for item in ranked] == ["priced", "unpriced"]


def test_json_mode_filters_unsupported_models() -> None:
    json_ok = _candidate(model_id="json", is_json_mode_supported=True)
    json_no = _candidate(model_id="plain", is_json_mode_supported=False)
    ranked = select_routing_candidates(
        [json_no, json_ok],
        strategy="fastest",
        require_streaming=False,
        require_tools=False,
        require_json_mode=True,
    )
    assert [item.model_id for item in ranked] == ["json"]


def test_circuit_opens_after_threshold_and_half_opens_after_cooldown() -> None:
    breaker = CircuitBreaker(failure_threshold=2, open_duration_seconds=10, half_open_max_calls=1)
    breaker.record_failure(100.0)
    breaker.record_failure(101.0)
    assert breaker.state == CircuitState.OPEN
    assert breaker.allow_request(105.0) is False
    assert breaker.allow_request(112.0) is True
    assert breaker.state == CircuitState.HALF_OPEN
    breaker.record_success()
    assert breaker.state == CircuitState.CLOSED


def test_refund_eligibility_rejects_unknown_and_already_refunded() -> None:
    assert check_refund_eligibility(None)["eligible"] is False
    refunded = MockOrder("ord_1002", "delivered", "1", True, True, False, "already")
    assert check_refund_eligibility(refunded)["eligible"] is False
