"""Token budget (brief §3.4): keep what is sent to the model within its context window so small local
models stay usable. Older conversation turns are dropped first, then older tool results are shortened; the
latest question and the latest tool results stay whole."""

from __future__ import annotations

import json
from typing import Any

CHARS_PER_TOKEN = 4  # a deliberately rough estimate; the share below leaves room for the answer
SHARE = 0.6  # use at most this share of the context window for the prompt
DEFAULT_WINDOW = 8192
KEEP_TOOL_RESULTS = 2
SHORT = 600  # characters kept from an older tool result


def tokens(value: Any) -> int:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return len(text) // CHARS_PER_TOKEN + 1


def fit(
    system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]], window: int | None
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """A copy of ``messages`` that fits the budget, and what was done to fit it."""
    limit = int((window or DEFAULT_WINDOW) * SHARE)
    msgs = [dict(m) for m in messages]
    fixed = tokens(system) + tokens(tools)

    def total() -> int:
        return fixed + sum(tokens(m.get("content") or "") + tokens(m.get("tool_calls") or []) for m in msgs)

    before = total()
    dropped = shortened = 0
    # 1. earlier turns of the conversation (marked history), oldest first
    while total() > limit and any(m.get("history") for m in msgs):
        i = next(i for i, m in enumerate(msgs) if m.get("history"))
        msgs.pop(i)
        dropped += 1
    # 2. older tool results, oldest first, keeping the latest ones whole
    tool_idx = [i for i, m in enumerate(msgs) if m["role"] == "tool"]
    for i in tool_idx[:-KEEP_TOOL_RESULTS] if len(tool_idx) > KEEP_TOOL_RESULTS else []:
        if total() <= limit:
            break
        content = str(msgs[i].get("content") or "")
        if len(content) > SHORT:
            cut = content[:SHORT] + " … [shortened to fit the model's context]"
            if content.startswith("<data"):
                cut += "\n</data>"  # the data block stays closed
            msgs[i]["content"] = cut
            shortened += 1
    return msgs, {
        "window": window,
        "limit": limit,
        "tokens_before": before,
        "tokens_after": total(),
        "dropped_turns": dropped,
        "shortened_results": shortened,
    }
