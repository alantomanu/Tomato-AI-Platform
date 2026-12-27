"""Provider adapters hide reasoning and keep thinking token counts."""

from __future__ import annotations

from infrastructure.tomato.providers import (
    _from_gemini_response,
    _groq_request_payload,
    _groq_usage_tokens,
)


def test_groq_hides_gpt_oss_reasoning() -> None:
    payload = _groq_request_payload("openai/gpt-oss-20b", {"messages": [], "stream": False})
    assert payload["include_reasoning"] is False
    assert "reasoning_format" not in payload


def test_groq_hides_qwen_reasoning() -> None:
    payload = _groq_request_payload("qwen/qwen3.8-27b", {"messages": [], "stream": False})
    assert payload["reasoning_format"] == "hidden"
    assert "include_reasoning" not in payload


def test_groq_usage_reads_reasoning_tokens() -> None:
    prompt, output, thinking = _groq_usage_tokens(
        {
            "prompt_tokens": 11,
            "completion_tokens": 40,
            "completion_tokens_details": {"reasoning_tokens": 15},
        }
    )
    assert prompt == 11
    assert output == 40
    assert thinking == 15


def test_gemini_skips_thought_parts_and_counts_thoughts() -> None:
    result = _from_gemini_response(
        {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "internal plan", "thought": True},
                            {"text": "Order ord_1001 is eligible."},
                        ]
                    }
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 9,
                "candidatesTokenCount": 8,
                "thoughtsTokenCount": 21,
            },
        },
        "gemini-3.5-flash-lite",
    )
    assert result.content == "Order ord_1001 is eligible."
    assert result.input_tokens == 9
    assert result.thinking_tokens == 21
    assert result.output_tokens == 29
