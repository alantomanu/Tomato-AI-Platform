"""Idempotent persistence of gateway traces, attempts, and usage."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.database.tomato_models import ProviderAttempt, RequestTrace, UsageRecord


class SqlAlchemyTracePersistence:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def persist_completed_request(self, payload: dict[str, Any]) -> None:
        request_id = str(payload["request_id"])
        existing = await self._session.scalar(
            select(RequestTrace).where(RequestTrace.request_id == request_id)
        )
        if existing is not None:
            return
        trace = RequestTrace(
            id=uuid4(),
            request_id=request_id,
            team_id=UUID(str(payload["team_id"])),
            api_key_id=UUID(str(payload["api_key_id"])) if payload.get("api_key_id") else None,
            requested_model=str(payload.get("requested_model") or "auto"),
            selected_model_id=(
                UUID(str(payload["selected_model_id"])) if payload.get("selected_model_id") else None
            ),
            request_status=str(payload.get("request_status") or "failed"),
            is_streaming=bool(payload.get("is_streaming")),
            is_cache_hit=bool(payload.get("is_cache_hit")),
            is_fallback_used=bool(payload.get("is_fallback_used")),
            total_latency_ms=payload.get("total_latency_ms"),
            error_code=payload.get("error_code"),
            error_message=payload.get("error_message"),
            record_metadata={"event_id": payload.get("event_id")},
        )
        self._session.add(trace)
        await self._session.flush()
        last_success_attempt_id = None
        for attempt in payload.get("attempts") or []:
            row = ProviderAttempt(
                id=uuid4(),
                trace_id=trace.id,
                provider_id=UUID(str(attempt["provider_id"])),
                model_id=UUID(str(attempt["model_id"])),
                attempt_number=int(attempt.get("attempt_number") or 1),
                attempt_type=str(attempt.get("attempt_type") or "primary"),
                status=str(attempt.get("status") or "failed"),
                http_status_code=attempt.get("http_status_code"),
                latency_ms=attempt.get("latency_ms"),
                input_tokens=attempt.get("input_tokens"),
                output_tokens=attempt.get("output_tokens"),
                thinking_tokens=attempt.get("thinking_tokens"),
                error_code=attempt.get("error_code"),
                started_at=_parse_dt(attempt.get("started_at")),
                completed_at=datetime.now(UTC),
            )
            self._session.add(row)
            await self._session.flush()
            if row.status == "success":
                last_success_attempt_id = row.id
        usage = payload.get("usage")
        if usage and last_success_attempt_id is not None:
            existing_usage = await self._session.scalar(
                select(UsageRecord).where(UsageRecord.provider_attempt_id == last_success_attempt_id)
            )
            if existing_usage is None:
                self._session.add(
                    UsageRecord(
                        id=uuid4(),
                        trace_id=trace.id,
                        provider_attempt_id=last_success_attempt_id,
                        team_id=trace.team_id,
                        model_id=UUID(str(usage["model_id"])),
                        model_pricing_id=(
                            UUID(str(usage["model_pricing_id"]))
                            if usage.get("model_pricing_id")
                            else None
                        ),
                        input_tokens=int(usage.get("input_tokens") or 0),
                        output_tokens=int(usage.get("output_tokens") or 0),
                        thinking_tokens=int(usage.get("thinking_tokens") or 0),
                        total_tokens=int(usage.get("total_tokens") or 0),
                        input_cost=Decimal(str(usage.get("input_cost") or "0")),
                        output_cost=Decimal(str(usage.get("output_cost") or "0")),
                        total_cost=Decimal(str(usage.get("total_cost") or "0")),
                        currency=str(usage.get("currency") or "USD"),
                        total_cost_inr=Decimal(str(usage.get("total_cost_inr") or "0")),
                        is_billable=True,
                        usage_source=str(usage.get("usage_source") or "estimated"),
                    )
                )
        await self._session.flush()


def _parse_dt(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    return datetime.now(UTC)
