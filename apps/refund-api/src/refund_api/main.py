"""Refund-resolution reference API and chat page."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from refund_api.agent import run_turn

_ROOT = Path(__file__).resolve().parents[2]
_CHAT_PAGE = Path(__file__).resolve().parent / "templates" / "chat.html"
load_dotenv(_ROOT / ".env", override=False)
logger = logging.getLogger("refund_api")

app = FastAPI(title="Tomato Refund Agent", version="0.1.0")


class ChatBody(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat")
async def chat(body: ChatBody) -> dict[str, str]:
    session_id = body.session_id or str(uuid.uuid4())
    try:
        result = await run_turn(session_id, body.message)
    except Exception as exc:
        logger.exception("Refund turn failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Refund agent could not complete the turn") from exc
    return {
        "session_id": str(result["session_id"]),
        "request_id": str(result["request_id"]),
        "reply": str(result["reply"]),
    }


@app.get("/", response_class=HTMLResponse)
def chat_page() -> str:
    return _CHAT_PAGE.read_text(encoding="utf-8")
