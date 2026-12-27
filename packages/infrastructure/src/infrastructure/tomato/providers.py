"""Gemini and Groq chat adapters plus a deterministic fake provider for tests."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

import httpx
from application.tomato.ports import ProviderChatResult, ProviderError
from domain.tomato.reasoning import strip_reasoning_text

logger = logging.getLogger(__name__)


class FakeChatProvider:
    def __init__(self, slug: str, *, fail: bool = False, content: str = "ok") -> None:
        self.slug = slug
        self.fail = fail
        self.content = content
        self.calls = 0
        self.last_request: dict[str, Any] | None = None

    async def complete(
        self, *, model: str, request: dict[str, Any], timeout_seconds: float
    ) -> ProviderChatResult:
        self.calls += 1
        self.last_request = request
        if self.fail:
            raise ProviderError("unavailable", f"{self.slug} unavailable", http_status=503, retryable=True)
        if request.get("response_format"):
            return ProviderChatResult(
                content='{"status":"ok"}',
                finish_reason="stop",
                input_tokens=10,
                output_tokens=6,
                thinking_tokens=0,
                raw_model=model,
            )
        tool_calls = []
        if request.get("tools"):
            tool_calls = [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": request["tools"][0].get("function", {}).get("name", "get_order_details"),
                        "arguments": '{"order_id":"ord_1001"}',
                    },
                }
            ]
            return ProviderChatResult(
                content=None,
                finish_reason="tool_calls",
                tool_calls=tool_calls,
                input_tokens=12,
                output_tokens=8,
                thinking_tokens=0,
                raw_model=model,
            )
        return ProviderChatResult(
            content=self.content,
            finish_reason="stop",
            input_tokens=10,
            output_tokens=6,
            thinking_tokens=0,
            raw_model=model,
        )

    async def stream(
        self, *, model: str, request: dict[str, Any], timeout_seconds: float
    ) -> AsyncIterator[dict[str, Any]]:
        result = await self.complete(model=model, request=request, timeout_seconds=timeout_seconds)
        if result.tool_calls:
            yield {"delta": {"tool_calls": result.tool_calls}, "finish_reason": "tool_calls"}
        else:
            yield {"delta": {"content": result.content or ""}, "finish_reason": None}
            yield {
                "delta": {},
                "finish_reason": "stop",
                "usage": {"prompt_tokens": 10, "completion_tokens": 6, "thinking_tokens": 0},
            }

    async def ping(self, timeout_seconds: float) -> bool:
        return not self.fail


class GroqChatProvider:
    slug = "groq"

    def __init__(self, api_key: str, base_url: str = "https://api.groq.com/openai/v1") -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    async def complete(
        self, *, model: str, request: dict[str, Any], timeout_seconds: float
    ) -> ProviderChatResult:
        payload = _groq_request_payload(model, {**request, "model": model, "stream": False})
        data = await self._post("/chat/completions", payload, timeout_seconds)
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        usage = data.get("usage") or {}
        prompt_tokens, output_tokens, thinking_tokens = _groq_usage_tokens(usage)
        return ProviderChatResult(
            content=strip_reasoning_text(message.get("content")),
            finish_reason=choice.get("finish_reason") or "stop",
            tool_calls=message.get("tool_calls") or [],
            input_tokens=prompt_tokens,
            output_tokens=output_tokens,
            thinking_tokens=thinking_tokens,
            raw_model=data.get("model") or model,
        )

    async def stream(
        self, *, model: str, request: dict[str, Any], timeout_seconds: float
    ) -> AsyncIterator[dict[str, Any]]:
        payload = _groq_request_payload(model, {**request, "model": model, "stream": True})
        timeout = httpx.Timeout(timeout_seconds)
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                async with client.stream(
                    "POST", f"{self._base_url}/chat/completions", json=payload, headers=headers
                ) as response:
                    _raise_for_status(self.slug, response.status_code)
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        chunk = json.loads(data)
                        choice = (chunk.get("choices") or [{}])[0]
                        yield {
                            "delta": _visible_groq_delta(choice.get("delta") or {}),
                            "finish_reason": choice.get("finish_reason"),
                            "usage": _openai_usage_with_thinking(chunk.get("usage")),
                        }
            except httpx.TimeoutException as exc:
                raise ProviderError("timeout", "Groq timed out", retryable=True) from exc
            except httpx.RequestError as exc:
                raise ProviderError("unavailable", "Groq unavailable", retryable=True) from exc

    async def ping(self, timeout_seconds: float) -> bool:
        timeout = httpx.Timeout(timeout_seconds)
        headers = {"Authorization": f"Bearer {self._api_key}"}
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(f"{self._base_url}/models", headers=headers)
            return response.status_code < 500

    async def _post(self, path: str, payload: dict[str, Any], timeout_seconds: float) -> dict[str, Any]:
        timeout = httpx.Timeout(timeout_seconds)
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                response = await client.post(f"{self._base_url}{path}", json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                raise ProviderError("timeout", "Groq timed out", retryable=True) from exc
            except httpx.RequestError as exc:
                raise ProviderError("unavailable", "Groq unavailable", retryable=True) from exc
            _raise_for_status(self.slug, response.status_code)
            return response.json()


class GeminiChatProvider:
    slug = "gemini"

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    async def complete(
        self, *, model: str, request: dict[str, Any], timeout_seconds: float
    ) -> ProviderChatResult:
        payload = _to_gemini_payload(request)
        data = await self._post(f"/models/{model}:generateContent", payload, timeout_seconds)
        return _from_gemini_response(data, model)

    async def stream(
        self, *, model: str, request: dict[str, Any], timeout_seconds: float
    ) -> AsyncIterator[dict[str, Any]]:
        payload = _to_gemini_payload(request)
        timeout = httpx.Timeout(timeout_seconds)
        headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}
        url = f"{self._base_url}/models/{model}:streamGenerateContent?alt=sse"
        usage: dict[str, Any] | None = None
        finish_reason = "stop"
        tool_calls: list[dict[str, Any]] = []
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                async with client.stream("POST", url, json=payload, headers=headers) as response:
                    _raise_for_status(self.slug, response.status_code)
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw:
                            continue
                        chunk = json.loads(raw)
                        mapped = _from_gemini_response(chunk, model)
                        if mapped.tool_calls:
                            tool_calls.extend(mapped.tool_calls)
                            finish_reason = "tool_calls"
                            yield {
                                "delta": {"tool_calls": mapped.tool_calls},
                                "finish_reason": None,
                            }
                        elif mapped.content:
                            yield {"delta": {"content": mapped.content}, "finish_reason": None}
                        if mapped.input_tokens is not None or mapped.output_tokens is not None:
                            usage = {
                                "prompt_tokens": mapped.input_tokens,
                                "completion_tokens": mapped.output_tokens,
                                "thinking_tokens": mapped.thinking_tokens or 0,
                            }
            except httpx.TimeoutException as exc:
                raise ProviderError("timeout", "Gemini timed out", retryable=True) from exc
            except httpx.RequestError as exc:
                raise ProviderError("unavailable", "Gemini unavailable", retryable=True) from exc
        yield {
            "delta": {},
            "finish_reason": finish_reason if not tool_calls else "tool_calls",
            "usage": usage,
        }

    async def ping(self, timeout_seconds: float) -> bool:
        timeout = httpx.Timeout(timeout_seconds)
        headers = {"x-goog-api-key": self._api_key}
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(f"{self._base_url}/models", headers=headers)
            return response.status_code < 500

    async def _post(self, path: str, payload: dict[str, Any], timeout_seconds: float) -> dict[str, Any]:
        timeout = httpx.Timeout(timeout_seconds)
        headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                response = await client.post(f"{self._base_url}{path}", json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                raise ProviderError("timeout", "Gemini timed out", retryable=True) from exc
            except httpx.RequestError as exc:
                raise ProviderError("unavailable", "Gemini unavailable", retryable=True) from exc
            _raise_for_status(self.slug, response.status_code)
            return response.json()


def _raise_for_status(slug: str, status_code: int) -> None:
    if status_code < 400:
        return
    if status_code == 401:
        raise ProviderError("auth", f"{slug} rejected credentials", http_status=status_code)
    if status_code == 429:
        raise ProviderError("rate_limit", f"{slug} rate limited", http_status=status_code, retryable=True)
    if status_code >= 500:
        raise ProviderError("unavailable", f"{slug} unavailable", http_status=status_code, retryable=True)
    if status_code == 404:
        raise ProviderError("unavailable", f"{slug} model is unavailable", http_status=status_code, retryable=True)
    raise ProviderError("invalid_request", f"{slug} rejected the request", http_status=status_code)


def _to_gemini_payload(request: dict[str, Any]) -> dict[str, Any]:
    contents: list[dict[str, Any]] = []
    system_parts: list[dict[str, str]] = []
    for message in request.get("messages") or []:
        role = message.get("role")
        if role == "system":
            system_parts.append({"text": message.get("content") or ""})
            continue
        if role == "tool":
            contents.append(
                {
                    "role": "user",
                    "parts": [
                        {
                            "functionResponse": {
                                "name": message.get("name") or "tool",
                                "response": {"content": message.get("content") or ""},
                            }
                        }
                    ],
                }
            )
            continue
        gemini_role = "model" if role == "assistant" else "user"
        parts: list[dict[str, Any]] = []
        if message.get("content"):
            parts.append({"text": message["content"]})
        for tool_call in message.get("tool_calls") or []:
            function = tool_call.get("function") or {}
            args = function.get("arguments") or "{}"
            try:
                parsed = json.loads(args) if isinstance(args, str) else args
            except json.JSONDecodeError:
                parsed = {"raw": args}
            parts.append({"functionCall": {"name": function.get("name"), "args": parsed}})
        contents.append({"role": gemini_role, "parts": parts or [{"text": ""}]})
    payload: dict[str, Any] = {"contents": contents}
    if system_parts:
        payload["systemInstruction"] = {"parts": system_parts}
    tools = request.get("tools") or []
    declarations = []
    for tool in tools:
        function = tool.get("function") or tool
        declarations.append(
            {
                "name": function.get("name"),
                "description": function.get("description") or "",
                "parameters": function.get("parameters") or {"type": "object", "properties": {}},
            }
        )
    if declarations:
        payload["tools"] = [{"functionDeclarations": declarations}]
    if request.get("response_format"):
        payload["generationConfig"] = {"responseMimeType": "application/json"}
    return payload


def _from_gemini_response(data: dict[str, Any], model: str) -> ProviderChatResult:
    candidate = (data.get("candidates") or [{}])[0]
    parts = ((candidate.get("content") or {}).get("parts")) or []
    texts: list[str] = []
    tool_calls: list[dict[str, Any]] = []
    for index, part in enumerate(parts):
        if part.get("thought"):
            continue
        if "text" in part:
            texts.append(part.get("text") or "")
        function_call = part.get("functionCall")
        if function_call:
            tool_calls.append(
                {
                    "id": f"call_{index+1}",
                    "type": "function",
                    "function": {
                        "name": function_call.get("name"),
                        "arguments": json.dumps(function_call.get("args") or {}),
                    },
                }
            )
    usage = data.get("usageMetadata") or {}
    finish = "tool_calls" if tool_calls else "stop"
    prompt_tokens, output_tokens, thinking_tokens = _gemini_usage_tokens(usage)
    return ProviderChatResult(
        content=strip_reasoning_text("".join(texts) or None),
        finish_reason=finish,
        tool_calls=tool_calls,
        input_tokens=prompt_tokens,
        output_tokens=output_tokens,
        thinking_tokens=thinking_tokens,
        raw_model=model,
    )


def _groq_request_payload(model: str, request: dict[str, Any]) -> dict[str, Any]:
    payload = dict(request)
    name = model.lower()
    if "gpt-oss" in name:
        payload["include_reasoning"] = False
        payload.pop("reasoning_format", None)
        return payload
    if "qwen" in name:
        payload["reasoning_format"] = "hidden"
        payload.pop("include_reasoning", None)
    return payload


def _visible_groq_delta(delta: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in delta.items() if key not in {"reasoning", "reasoning_content"}}


def _openai_usage_with_thinking(usage: dict[str, Any] | None) -> dict[str, Any] | None:
    if not usage:
        return usage
    prompt_tokens, output_tokens, thinking_tokens = _groq_usage_tokens(usage)
    mapped = dict(usage)
    mapped["prompt_tokens"] = prompt_tokens
    mapped["completion_tokens"] = output_tokens
    mapped["thinking_tokens"] = thinking_tokens
    return mapped


def _groq_usage_tokens(
    usage: dict[str, Any],
) -> tuple[int | None, int | None, int]:
    details = usage.get("completion_tokens_details") or {}
    thinking = details.get("reasoning_tokens")
    if thinking is None:
        thinking = usage.get("reasoning_tokens")
    if thinking is None:
        thinking = usage.get("thinking_tokens")
    return usage.get("prompt_tokens"), usage.get("completion_tokens"), int(thinking or 0)


def _gemini_usage_tokens(
    usage: dict[str, Any],
) -> tuple[int | None, int | None, int]:
    prompt = usage.get("promptTokenCount")
    candidates = usage.get("candidatesTokenCount")
    thoughts = usage.get("thoughtsTokenCount")
    thinking = int(thoughts or 0)
    if candidates is None and thoughts is None:
        return prompt, None, thinking
    return prompt, int(candidates or 0) + thinking, thinking
