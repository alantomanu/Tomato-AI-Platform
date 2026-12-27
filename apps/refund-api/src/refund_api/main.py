"""Refund-resolution reference API and simple chat page."""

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
    return """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Tomato refund agent</title>
    <style>
      body { font-family: Manrope, sans-serif; margin: 0; background: #f6f8fb; color: #122; }
      main { max-width: 40rem; margin: 0 auto; padding: 1.25rem; }
      #log { min-height: 16rem; background: #fff; border: 1px solid #d5deea; border-radius: 12px; padding: 1rem; }
      form { display: flex; gap: 0.5rem; margin-top: 1rem; }
      input { flex: 1; padding: 0.75rem; border-radius: 999px; border: 1px solid #d5deea; }
      button { background: #d64000; color: #fff; border: 0; border-radius: 999px; padding: 0.75rem 1rem; }
    </style>
  </head>
  <body>
    <main>
      <h1>Tomato refund agent</h1>
      <p>Ask about orders ord_1001, ord_1002, or ord_1003. LLM calls go through the Tomato gateway.</p>
      <div id="log"></div>
      <form id="chat">
        <input id="message" name="message" placeholder="Can I refund ord_1001?" required />
        <button type="submit">Send</button>
      </form>
    </main>
    <script>
      const log = document.getElementById("log");
      const form = document.getElementById("chat");
      let sessionId = null;
      function escapeHtml(value) {
        return String(value)
          .replaceAll("&", "&amp;")
          .replaceAll("<", "&lt;")
          .replaceAll(">", "&gt;")
          .replaceAll('"', "&quot;")
          .replaceAll("'", "&#39;");
      }
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const input = document.getElementById("message");
        const message = input.value.trim();
        if (!message) return;
        log.insertAdjacentHTML("beforeend", "<p><strong>You:</strong> " + escapeHtml(message) + "</p>");
        input.value = "";
        const response = await fetch("/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message, session_id: sessionId }),
        });
        const data = await response.json();
        sessionId = data.session_id || sessionId;
        log.insertAdjacentHTML(
          "beforeend",
          "<p><strong>Agent:</strong> " + escapeHtml(data.reply || data.detail || "Request failed") + "</p>",
        );
      });
    </script>
  </body>
</html>
"""
