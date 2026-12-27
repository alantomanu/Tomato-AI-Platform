"""W3C trace context on event envelopes (API → outbox/Redis → worker)."""

from __future__ import annotations

import dataclasses
from contextlib import contextmanager
from typing import Iterator

from eventing import EventEnvelope


def merge_active_otel_trace_into_event_envelope(envelope: EventEnvelope) -> EventEnvelope:
    """
    If metadata has no ``traceparent`` and the current OTel span is valid,
    inject W3C ``traceparent`` / ``tracestate`` from the active context.
    """
    if envelope.metadata.traceparent is not None:
        return envelope
    try:
        from opentelemetry import trace
        from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
    except ImportError:
        return envelope

    span = trace.get_current_span()
    if not span.get_span_context().is_valid:
        return envelope

    carrier: dict[str, str] = {}
    TraceContextTextMapPropagator().inject(carrier)
    traceparent = carrier.get("traceparent")
    if not traceparent:
        return envelope

    new_metadata = dataclasses.replace(
        envelope.metadata,
        traceparent=traceparent,
        tracestate=carrier.get("tracestate"),
    )
    return dataclasses.replace(envelope, metadata=new_metadata)


@contextmanager
def envelope_trace_context(
    envelope: EventEnvelope,
    *,
    span_name: str = "messaging.consume",
) -> Iterator[None]:
    """
    Attach W3C context from envelope metadata and optionally record a span.

    When ``traceparent`` is absent, processing continues as a new trace root.
    """
    try:
        from opentelemetry import context as otel_context
        from opentelemetry import trace
        from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
    except ImportError:
        yield
        return

    carrier: dict[str, str] = {}
    if envelope.metadata.traceparent:
        carrier["traceparent"] = envelope.metadata.traceparent
    if envelope.metadata.tracestate:
        carrier["tracestate"] = envelope.metadata.tracestate

    prop = TraceContextTextMapPropagator()
    ctx = prop.extract(carrier)
    token = otel_context.attach(ctx)
    tracer = trace.get_tracer(__name__, "1.0")
    try:
        with tracer.start_as_current_span(
            span_name,
            attributes={
                "eventing.event.type": envelope.event_type,
                "eventing.event.id": envelope.event_id,
            },
        ):
            yield
    finally:
        otel_context.detach(token)
