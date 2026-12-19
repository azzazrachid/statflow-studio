"""How the assistant drives a model (brief §3.2 capability detection).

* ``tools``: the model calls StatFlow's tools natively.
* ``json``: the model cannot call tools, so each step asks for one JSON object (constrained by a JSON schema
  where the server supports it) naming a tool and its arguments, or giving the answer.
* ``parser``: no usable model; StatFlow's rules and templates answer (the same as AI off).

``auto`` picks ``tools`` when the model reports tool support (or does not say), switches to ``json`` when the
server rejects tools, and to ``parser`` when the JSON answers cannot be read. The interface shows the mode.
"""

from __future__ import annotations

import json
import threading
from typing import Any

from statflow_core.guide.providers import ProviderError, Reply

UNREADABLE = "The model's answers could not be read as JSON."
_CAPS: dict[tuple[str, str, str], dict[str, Any]] = {}
_LOCK = threading.Lock()


def _key(provider: Any) -> tuple[str, str, str]:
    return (provider.name, provider.model, getattr(provider, "url", ""))


def capabilities(provider: Any) -> dict[str, Any]:
    """Context window, tool calling and structured output, asked once per model and remembered."""
    key = _key(provider)
    with _LOCK:
        if key in _CAPS:
            return dict(_CAPS[key])
    try:
        caps = dict(provider.capabilities())
    except ProviderError as exc:
        caps = {"context_window": None, "tools": None, "structured": None, "error": str(exc)}
    with _LOCK:
        _CAPS[key] = caps
    return dict(caps)


def remember(provider: Any, **changes: Any) -> None:
    key = _key(provider)
    with _LOCK:
        _CAPS.setdefault(key, {"context_window": None, "tools": None, "structured": None}).update(changes)


def forget(provider: Any) -> None:
    with _LOCK:
        _CAPS.pop(_key(provider), None)


def forget_all() -> None:
    with _LOCK:
        _CAPS.clear()


def choose_mode(provider: Any, setting: str = "auto") -> str:
    if provider is None or setting == "parser":
        return "parser"
    if setting in ("tools", "json"):
        return setting
    caps = capabilities(provider)
    if caps.get("tools") is False:
        return "json" if caps.get("structured") is not False else "parser"
    return "tools"


def _schema(tools: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "tool": {"type": "string", "enum": [t["name"] for t in tools] + ["answer"]},
            "args": {"type": "object"},
            "text": {"type": "string"},
        },
        "required": ["tool", "args", "text"],
        "additionalProperties": False,
    }


def _instructions(tools: list[dict[str, Any]]) -> str:
    lines = [
        "You cannot call tools directly. Reply with exactly one JSON object and nothing else:",
        '{"tool": "<tool name>", "args": {...}, "text": ""} to use a tool, or',
        '{"tool": "answer", "args": {}, "text": "<your answer to the user>"} when you are done.',
        "Tools:",
    ]
    for t in tools:
        props = ", ".join(t["input_schema"].get("properties", {}).keys()) or "no arguments"
        lines.append(f"- {t['name']}({props}): {t['description']}")
    return "\n".join(lines)


class JsonToolAdapter:
    """Gives a model without tool calling the same ``chat`` interface, through structured JSON output."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.name = inner.name
        self.model = inner.model
        self.leaves_machine = getattr(inner, "leaves_machine", True)

    def _flatten(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                c = m["tool_calls"][0]
                out.append(
                    {
                        "role": "assistant",
                        "content": json.dumps({"tool": c["name"], "args": c["args"], "text": ""}),
                    }
                )
            elif m["role"] == "tool":
                out.append({"role": "user", "content": f"Result of {m['name']}:\n{m['content']}"})
            else:
                out.append({"role": m["role"], "content": m.get("content") or ""})
        return out

    def chat(
        self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]], **kw: Any
    ) -> Reply:
        on_text = kw.pop("on_text", None)
        wire = self._flatten(messages)
        for attempt in range(2):
            reply = self.inner.chat(
                system + "\n\n" + _instructions(tools), wire, [], schema=_schema(tools), **kw
            )
            try:
                data = json.loads(reply.text.strip().removeprefix("```json").removesuffix("```").strip())
                tool = str(data["tool"])
            except (ValueError, KeyError, TypeError):
                if attempt == 0:
                    wire = [*wire, {"role": "user", "content": "Reply with one JSON object only."}]
                    continue
                remember(self.inner, structured=False)
                raise ProviderError(
                    "The model's answers could not be read as JSON.", "no_structured"
                ) from None
            if tool == "answer":
                text = str(data.get("text") or "")
                if on_text and text:
                    on_text(text)
                return Reply(text=text)
            args = data.get("args") if isinstance(data.get("args"), dict) else {}
            return Reply(text="", tool_calls=[{"id": f"json_{len(messages)}", "name": tool, "args": args}])
        raise ProviderError(
            "The model's answers could not be read as JSON.", "no_structured"
        )  # pragma: no cover
