"""OpenAI-compatible Tomato gateway routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from application.tomato.complete_chat import CompleteChat, chat_request_from_payload
from application.tomato.ports import ProviderError
from domain.tomato.errors import TomatoAuthenticationError, TomatoValidationError
from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse, StreamingResponse
from observability.context import get_request_id

from api.tomato.settings import TomatoRuntimeSettings
from api.wiring.tomato_dependencies import (
    TomatoSettingsDep,
    authenticate_gateway_key,
    get_complete_chat,
)

router = APIRouter(tags=["tomato-gateway"])


def _openai_error(status: int, message: str, code: str) -> JSONResponse:
    headers = {"Retry-After": "60"} if status == 429 else None
    return JSONResponse(
        status_code=status,
        content={"error": {"message": message, "type": "invalid_request_error", "code": code}},
        headers=headers,
    )


@router.post("/v1/chat/completions", response_model=None)
async def chat_completions(
    request: Request,
    settings: TomatoSettingsDep,
    gateway: Annotated[CompleteChat, Depends(get_complete_chat)],
    authorization: str | None = Header(default=None),
    x_tomato_chaos: str | None = Header(default=None, alias="X-Tomato-Chaos"),
    x_request_id: str | None = Header(default=None, alias="X-Request-ID"),
) -> JSONResponse | StreamingResponse:
    try:
        api_key = await authenticate_gateway_key(settings, authorization)
        payload = await request.json()
        chat_request = chat_request_from_payload(payload)
        request_id = (x_request_id or "").strip() or (get_request_id() or "").strip() or str(uuid.uuid4())
        chaos_provider = _parse_chaos(x_tomato_chaos, settings)
        if chat_request.stream:
            frames = gateway.stream(
                api_key=api_key,
                request=chat_request,
                request_id=request_id,
                chaos_provider=chaos_provider,
            )
            try:
                first_frame = await frames.__anext__()
            except StopAsyncIteration:
                first_frame = None

            async def _sse():
                if first_frame is not None:
                    yield first_frame
                async for frame in frames:
                    yield frame

            return StreamingResponse(
                _sse(),
                media_type="text/event-stream",
                headers={"x-request-id": request_id, "Cache-Control": "no-cache"},
            )
        result = await gateway.execute(
            api_key=api_key,
            request=chat_request,
            request_id=request_id,
            chaos_provider=chaos_provider,
        )
        return JSONResponse(result, headers={"x-request-id": request_id})
    except TomatoAuthenticationError as exc:
        return _openai_error(401, "Invalid API key", exc.code or "invalid_api_key")
    except TomatoValidationError as exc:
        status = (
            429
            if exc.code in {"rate_limit_exceeded", "budget_exceeded", "provider_quota_exceeded"}
            else 403
            if exc.code == "content_blocked"
            else 400
        )
        return _openai_error(status, str(exc), exc.code or "invalid_request")
    except ProviderError:
        return _openai_error(502, "The model provider is unavailable", "provider_unavailable")


def _parse_chaos(header: str | None, settings: TomatoRuntimeSettings) -> str | None:
    if not header or not settings.chaos_enabled:
        return None
    prefix = "fail-provider="
    value = header.strip()
    if value.startswith(prefix):
        return value[len(prefix) :].strip() or None
    return None
