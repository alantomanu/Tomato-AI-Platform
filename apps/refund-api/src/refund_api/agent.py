"""Refund agent loop. LLM calls go only through the Tomato gateway."""

from __future__ import annotations

import json
import os
import uuid
from typing import Any

import httpx
from domain.tomato.reasoning import strip_reasoning_text

from refund_api.orders import check_eligibility, get_order_details, initiate_refund

_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_details",
            "description": "Look up a mock Tomato order by id.",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_refund_eligibility",
            "description": "Check whether a mock order can be refunded.",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "initiate_refund",
            "description": "Initiate a mock refund after eligibility is confirmed.",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"],
            },
        },
    },
]

_SESSIONS: dict[str, list[dict[str, Any]]] = {}
_MAX_OUTPUT_CHARS = 4000


def _execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    order_id = str(arguments.get("order_id") or "").strip()
    if not order_id:
        return {"error": "order_id is required"}
    if name == "get_order_details":
        return get_order_details(order_id)
    if name == "check_refund_eligibility":
        return check_eligibility(order_id)
    if name == "initiate_refund":
        eligibility = check_eligibility(order_id)
        if not eligibility.get("eligible"):
            return {
                "initiated": False,
                "order_id": order_id,
                "reason": eligibility.get("reason"),
            }
        return initiate_refund(order_id)
    return {"error": f"unknown tool {name}"}


async def run_turn(session_id: str, user_message: str) -> dict[str, Any]:
    gateway = (os.getenv("TOMATO_GATEWAY_URL") or "http://127.0.0.1:8000").rstrip("/")
    api_key = (os.getenv("TOMATO_API_KEY") or "").strip()
    if not api_key or api_key == "CHANGE_ME":
        raise RuntimeError("TOMATO_API_KEY is required for the refund agent")
    model = (os.getenv("TOMATO_CHAT_MODEL") or "auto").strip()
    max_loops = int(os.getenv("REFUND_MAX_TOOL_LOOPS") or "6")
    request_id = str(uuid.uuid4())
    history = _SESSIONS.setdefault(
        session_id,
        [
            {
                "role": "system",
                "content": (
                    "You are Tomato's refund assistant. Use tools for order facts. "
                    "Never invent refunds. Explain clearly when a refund cannot start. "
                    "Ask before initiating a refund. Call initiate_refund only after the customer confirms. "
                    "Reply to the customer with only the final answer. "
                    "Do not include planning, checks, or reasoning."
                ),
            }
        ],
    )
    history.append({"role": "user", "content": user_message[:2000]})
    timeout = httpx.Timeout(45.0)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Request-ID": request_id,
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        for _ in range(max_loops):
            response = await client.post(
                f"{gateway}/v1/chat/completions",
                headers=headers,
                json={"model": model, "messages": history, "tools": _TOOLS},
            )
            response.raise_for_status()
            payload = response.json()
            message = ((payload.get("choices") or [{}])[0].get("message")) or {}
            tool_calls = message.get("tool_calls") or []
            visible = strip_reasoning_text(message.get("content"))
            history.append(
                {
                    "role": "assistant",
                    "content": visible,
                    "tool_calls": tool_calls or None,
                }
            )
            if not tool_calls:
                text = str(visible or "")[:_MAX_OUTPUT_CHARS]
                return {"session_id": session_id, "request_id": request_id, "reply": text}
            for call in tool_calls:
                function = call.get("function") or {}
                raw_args = function.get("arguments") or "{}"
                try:
                    parsed = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except json.JSONDecodeError:
                    parsed = {}
                if not isinstance(parsed, dict):
                    parsed = {}
                result = _execute_tool(str(function.get("name") or ""), parsed)
                history.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id") or "call_1",
                        "name": function.get("name"),
                        "content": json.dumps(result),
                    }
                )
    return {
        "session_id": session_id,
        "request_id": request_id,
        "reply": "The refund assistant stopped after the tool-loop limit.",
    }
