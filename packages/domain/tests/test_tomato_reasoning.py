"""Client-visible completions must hide model reasoning."""

from __future__ import annotations

from domain.tomato.reasoning import (
    ReasoningStreamFilter,
    strip_reasoning_text,
    visible_output_tokens,
)


def test_strip_reasoning_removes_think_tags() -> None:
    text = "<think>Check eligibility first.</think>\nYes, ord_1001 can be refunded."
    assert strip_reasoning_text(text) == "Yes, ord_1001 can be refunded."


def test_strip_reasoning_keeps_harmony_final_channel() -> None:
    text = (
        "<|channel|>analysis<|message|>Plan the refund.<|end|>"
        "<|channel|>final<|message|>Order ord_1001 is eligible.<|end|>"
    )
    assert strip_reasoning_text(text) == "Order ord_1001 is eligible."


def test_strip_reasoning_drops_unclosed_think() -> None:
    assert strip_reasoning_text("<think>still planning the answer") == ""


def test_visible_output_tokens_splits_thinking() -> None:
    assert visible_output_tokens(40, 12) == 28
    assert visible_output_tokens(5, 9) == 0


def test_stream_filter_holds_split_think_tags() -> None:
    stream = ReasoningStreamFilter()
    assert stream.push("Hello <thi") == "Hello "
    assert stream.push("nk>secret</think> world") == " world"
    assert stream.flush() == ""
