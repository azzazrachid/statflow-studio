"""Model providers for the Flow Guide: AI off (default), a local model through Ollama, or Claude with the
user's own key from the OS keychain (§9).

Conversations are kept in a neutral format::

    {"role": "user", "content": "..."}
    {"role": "assistant", "content": "...", "tool_calls": [{"id", "name", "args"}], "native": <provider data>}
    {"role": "tool", "id": "...", "name": "...", "content": "<json>"}

Each provider converts it to its own wire format. Keys are never written to disk by StatFlow.
"""

from __future__ import annotations

import contextlib
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol

KEYRING_SERVICE = "StatFlow Studio"
KEYRING_USER = "anthropic_api_key"
DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"


class ProviderError(RuntimeError):
    """The model could not be reached or refused; the Guide falls back to the deterministic path."""


@dataclass
class Reply:
    text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    native: Any = None
    stop: str = ""


class Provider(Protocol):
    name: str
    model: str

    def chat(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply: ...


# ----------------------------------------------------------------------------- keychain
def get_key() -> str | None:
    try:
        import keyring

        return keyring.get_password(KEYRING_SERVICE, KEYRING_USER)
    except Exception:
        return None


def set_key(value: str) -> None:
    import keyring

    keyring.set_password(KEYRING_SERVICE, KEYRING_USER, value)


def delete_key() -> None:
    import keyring
    from keyring.errors import PasswordDeleteError

    with contextlib.suppress(PasswordDeleteError):
        keyring.delete_password(KEYRING_SERVICE, KEYRING_USER)


# ----------------------------------------------------------------------------- Ollama
class OllamaProvider:
    name = "ollama"

    def __init__(self, model: str, url: str = DEFAULT_OLLAMA_URL, timeout: float = 180.0) -> None:
        self.model = model
        self.url = url.rstrip("/")
        self.timeout = timeout

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            self.url + path,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
                return data
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise ProviderError(f"Ollama returned {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ProviderError(f"Ollama is not reachable at {self.url}. Is it running?") from exc

    def models(self) -> list[str]:
        req = urllib.request.Request(self.url + "/api/tags")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return [m["name"] for m in json.loads(resp.read().decode("utf-8")).get("models", [])]
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise ProviderError(f"Ollama is not reachable at {self.url}.") from exc

    def chat(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply:
        wire: list[dict[str, Any]] = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "assistant":
                msg: dict[str, Any] = {"role": "assistant", "content": m.get("content", "")}
                if m.get("tool_calls"):
                    msg["tool_calls"] = [
                        {"function": {"name": c["name"], "arguments": c["args"]}} for c in m["tool_calls"]
                    ]
                wire.append(msg)
            elif m["role"] == "tool":
                wire.append({"role": "tool", "content": m["content"], "tool_name": m["name"]})
            else:
                wire.append({"role": "user", "content": m["content"]})
        body = {
            "model": self.model,
            "messages": wire,
            "stream": False,
            "options": {"temperature": 0},
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": t["name"],
                        "description": t["description"],
                        "parameters": t["input_schema"],
                    },
                }
                for t in tools
            ],
        }
        data = self._post("/api/chat", body)
        message = data.get("message", {})
        calls = []
        for i, c in enumerate(message.get("tool_calls") or []):
            fn = c.get("function", {})
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            calls.append({"id": f"call_{len(messages)}_{i}", "name": fn.get("name", ""), "args": args})
        return Reply(
            text=message.get("content", "") or "", tool_calls=calls, stop=data.get("done_reason", "")
        )


# ----------------------------------------------------------------------------- Claude
class AnthropicProvider:
    """Claude through the official Anthropic SDK, with the key from the OS keychain."""

    name = "anthropic"

    def __init__(self, model: str = DEFAULT_CLAUDE_MODEL, api_key: str | None = None) -> None:
        import anthropic

        key = api_key or get_key()
        if not key:
            raise ProviderError("No Claude API key is stored. Add one in Settings → AI.")
        self.model = model
        self._anthropic = anthropic
        self.client = anthropic.Anthropic(api_key=key, max_retries=2, timeout=120.0)

    def _wire(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        pending: list[dict[str, Any]] = []
        for m in messages:
            if m["role"] == "tool":
                pending.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": m["id"],
                        "content": m["content"],
                        "is_error": bool(m.get("is_error")),
                    }
                )
                continue
            if pending:  # all results of one assistant turn go back in a single user message
                out.append({"role": "user", "content": pending})
                pending = []
            if m["role"] == "assistant":
                # keep the provider's own blocks (including thinking) unchanged
                out.append({"role": "assistant", "content": m.get("native") or m.get("content") or ""})
            else:
                out.append({"role": "user", "content": m["content"]})
        if pending:
            out.append({"role": "user", "content": pending})
        return out

    def chat(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply:
        a = self._anthropic
        try:
            request: dict[str, Any] = {
                "model": self.model,
                "max_tokens": 16000,
                "system": system,
                "messages": self._wire(messages),
                "tools": [
                    {"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]}
                    for t in tools
                ],
                "output_config": {"effort": "medium"},
                # if Claude declines, the API retries on a fallback model chosen by refusal category
                "betas": ["server-side-fallback-2026-07-01"],
                "fallbacks": "default",
            }
            resp = self.client.beta.messages.create(**request)
        except a.AuthenticationError as exc:
            raise ProviderError("The Claude API key was rejected. Check it in Settings → AI.") from exc
        except a.RateLimitError as exc:
            raise ProviderError("Claude is rate-limited right now. Try again in a minute.") from exc
        except a.APIStatusError as exc:
            raise ProviderError(f"Claude returned an error ({exc.status_code}): {exc.message}") from exc
        except a.APIConnectionError as exc:
            raise ProviderError("Claude could not be reached. Check the internet connection.") from exc
        if resp.stop_reason == "refusal":
            raise ProviderError("Claude declined this request.")
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [
            {"id": b.id, "name": b.name, "args": dict(b.input or {})}
            for b in resp.content
            if b.type == "tool_use"
        ]
        native = [b.model_dump(exclude_none=True) for b in resp.content]
        return Reply(text=text, tool_calls=calls, native=native, stop=str(resp.stop_reason))


def make_provider(settings: dict[str, Any]) -> Provider | None:
    """The configured provider, or ``None`` when AI is off."""
    kind = settings.get("provider", "off")
    if kind == "ollama":
        return OllamaProvider(
            settings.get("ollama_model") or "qwen2.5:7b", settings.get("ollama_url") or DEFAULT_OLLAMA_URL
        )
    if kind == "anthropic":
        return AnthropicProvider(settings.get("anthropic_model") or DEFAULT_CLAUDE_MODEL)
    return None
