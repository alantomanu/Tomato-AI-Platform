"""Hide model reasoning from client-visible completions while keeping token counts."""

from __future__ import annotations

import re

_THINK_TAGS = ("think", "thinking", "reasoning", "reason")
_THINK_BLOCK = re.compile(
    r"<(think|thinking|reasoning|reason)\b[^>]*>.*?</\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
_THINK_UNCLOSED = re.compile(
    r"<(think|thinking|reasoning|reason)\b[^>]*>.*\Z",
    re.IGNORECASE | re.DOTALL,
)
_HARMONY_FINAL = re.compile(
    r"<\|channel\|>\s*final\s*<\|message\|>(.*?)(?:<\|end\|>|<\|return\|>|<\|start\|>|$)",
    re.IGNORECASE | re.DOTALL,
)
_HARMONY_ANALYSIS = re.compile(
    r"(?:<\|start\|>\s*assistant\s*)?<\|channel\|>\s*(?:analysis|commentary)\s*<\|message\|>.*?"
    r"(?:<\|end\|>|(?=<\|start\|>)|(?=<\|channel\|>)|$)",
    re.IGNORECASE | re.DOTALL,
)
_HARMONY_MARKERS = re.compile(r"<\|(?:start|end|message|channel|return|call)\|>", re.IGNORECASE)
_OPEN_TAG = re.compile(r"<(think|thinking|reasoning|reason)\b[^>]*>", re.IGNORECASE)
_CLOSE_TAG = re.compile(r"</(think|thinking|reasoning|reason)\s*>", re.IGNORECASE)
_HOLD_SUFFIX = 24


def strip_reasoning_text(content: str | None) -> str | None:
    """Return the client-visible answer with reasoning channels removed."""
    if content is None:
        return None
    text = str(content)
    if not text:
        return text
    finals = [match.group(1).strip() for match in _HARMONY_FINAL.finditer(text) if match.group(1).strip()]
    if finals:
        text = "\n".join(finals)
    else:
        text = _HARMONY_ANALYSIS.sub("", text)
        text = _HARMONY_MARKERS.sub("", text)
    text = _THINK_BLOCK.sub("", text)
    text = _THINK_UNCLOSED.sub("", text)
    return text.strip()


def visible_output_tokens(output_tokens: int, thinking_tokens: int) -> int:
    """Visible completion tokens after thinking tokens are split out of billed output."""
    return max(int(output_tokens) - int(thinking_tokens), 0)


class ReasoningStreamFilter:
    """Drop streamed reasoning tags even when a tag is split across chunks."""

    def __init__(self) -> None:
        self._pending = ""
        self._in_think = False

    def push(self, chunk: str) -> str:
        self._pending += chunk or ""
        return self._drain(hold_tail=True)

    def flush(self) -> str:
        visible = self._drain(hold_tail=False)
        leftover = "" if self._in_think else self._pending
        self._pending = ""
        self._in_think = False
        return visible + leftover

    def _drain(self, *, hold_tail: bool) -> str:
        emitted: list[str] = []
        while self._pending:
            if self._in_think:
                close = _CLOSE_TAG.search(self._pending)
                if close is None:
                    if hold_tail:
                        self._pending = self._pending[-_HOLD_SUFFIX:]
                    else:
                        self._pending = ""
                    break
                self._pending = self._pending[close.end() :]
                self._in_think = False
                continue
            open_tag = _OPEN_TAG.search(self._pending)
            if open_tag is None:
                if hold_tail and "<" in self._pending[-_HOLD_SUFFIX:]:
                    cut = self._pending.rfind("<")
                    emitted.append(self._pending[:cut])
                    self._pending = self._pending[cut:]
                else:
                    emitted.append(self._pending)
                    self._pending = ""
                break
            emitted.append(self._pending[: open_tag.start()])
            self._pending = self._pending[open_tag.end() :]
            self._in_think = True
        return "".join(emitted)
