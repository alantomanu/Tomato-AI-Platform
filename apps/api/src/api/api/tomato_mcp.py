"""MCP JSON-RPC endpoint over Tomato spend and health tools."""

from __future__ import annotations

import json
from typing import Annotated, Any

from application.tomato.mcp_tools import TomatoMcpTools
from domain.tomato.errors import TomatoValidationError
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from api.wiring.tomato_dependencies import get_mcp_tools

router = APIRouter(tags=["tomato-mcp"])

_PROTOCOL_VERSIONS = {"2024-11-05", "2025-03-26"}
_SERVER_INFO = {"name": "tomato-ai-platform", "version": "0.1.0"}


@router.get("/mcp")
async def mcp_info() -> dict[str, Any]:
    return {
        "name": _SERVER_INFO["name"],
        "transport": "streamable-http",
        "endpoint": "/mcp",
        "tools": ["top_spending_team", "spend_by_team", "gateway_health"],
    }


@router.post("/mcp")
async def mcp_rpc(
    request: Request,
    tools: Annotated[TomatoMcpTools, Depends(get_mcp_tools)],
) -> Response:
    try:
        payload = await request.json()
    except Exception:
        return _rpc_error(None, -32700, "Parse error")
    if isinstance(payload, list):
        return _rpc_error(None, -32600, "Batch requests are not supported")
    if not isinstance(payload, dict):
        return _rpc_error(None, -32600, "Invalid Request")
    method = payload.get("method")
    rpc_id = payload.get("id")
    if method == "notifications/initialized" or (method and rpc_id is None):
        return Response(status_code=202)
    if method == "initialize":
        requested = str((payload.get("params") or {}).get("protocolVersion") or "2024-11-05")
        version = requested if requested in _PROTOCOL_VERSIONS else "2024-11-05"
        return _rpc_result(
            rpc_id,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": _SERVER_INFO,
            },
        )
    if method == "ping":
        return _rpc_result(rpc_id, {})
    if method == "tools/list":
        return _rpc_result(rpc_id, {"tools": tools.list_tools()})
    if method == "tools/call":
        return await _call_tool(rpc_id, payload.get("params") or {}, tools)
    return _rpc_error(rpc_id, -32601, "Method not found")


async def _call_tool(rpc_id: Any, params: dict[str, Any], tools: TomatoMcpTools) -> JSONResponse:
    name = str(params.get("name") or "")
    arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
    try:
        result = await tools.call(name, arguments)
    except TomatoValidationError as exc:
        return _rpc_result(
            rpc_id,
            {
                "content": [{"type": "text", "text": str(exc)}],
                "isError": True,
            },
        )
    text = json.dumps(result, default=str)
    return _rpc_result(
        rpc_id,
        {
            "content": [{"type": "text", "text": text}],
            "structuredContent": result,
            "isError": False,
        },
    )


def _rpc_result(rpc_id: Any, result: dict[str, Any]) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": rpc_id, "result": result})


def _rpc_error(rpc_id: Any, code: int, message: str) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": rpc_id, "error": {"code": code, "message": message}})
