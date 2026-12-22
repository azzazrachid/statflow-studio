"""Model providers for the assistant (brief §3.1): AI off (default), local models through Ollama or any
OpenAI-compatible server (llama.cpp, LM Studio), OpenAI-compatible online APIs, and Claude. Keys live only
in the OS keychain.

Every provider offers the same interface: ``chat`` (optionally streaming text through ``on_text`` and
stopping when ``cancel`` is set), ``list_models``, ``health`` and ``capabilities``.

Conversations are kept in a neutral format::

    {"role": "user", "content": "..."}
    {"role": "assistant", "content": "...", "tool_calls": [{"id", "name", "args"}], "native": <provider data>}
    {"role": "tool", "id": "...", "name": "...", "content": "<json>"}

Each provider converts it to its own wire format. Keys are never written to disk by StatFlow.
"""

from __future__ import annotations

import contextlib
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, Protocol

KEYRING_SERVICE = "StatFlow Studio"
KEYRING_USERS = {"anthropic": "anthropic_api_key", "openai": "openai_compatible_api_key"}
KEYRING_USER = KEYRING_USERS["anthropic"]  # kept for older callers
DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_OPENAI_URL = "http://127.0.0.1:1234/v1"  # LM Studio; llama.cpp's server uses :8080/v1
SLOW_MS = 1500  # a health check slower than this shows "slow"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}

TextCallback = Callable[[str], None]


class ProviderError(RuntimeError):
    """The model could not be reached or refused; the assistant falls back to StatFlow's rules.

    ``code`` says what went wrong (offline, invalid_key, rate_limited, model_missing, timeout, refused,
    no_tools, cancelled, error) and ``fix`` the action the interface offers (open_settings, pull_model,
    switch_local, retry).
    """

    def __init__(self, message: str, code: str = "error", fix: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.fix = fix

    def to_dict(self) -> dict[str, str]:
        return {"message": str(self), "code": self.code, "fix": self.fix}


class Cancelled(ProviderError):
    def __init__(self) -> None:
        super().__init__("Stopped.", code="cancelled")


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


def leaves_machine(url: str) -> bool:
    """Does a request to ``url`` leave this computer?"""
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host not in LOOPBACK


def check_cancel(cancel: threading.Event | None) -> None:
    if cancel is not None and cancel.is_set():
        raise Cancelled()


# ----------------------------------------------------------------------------- keychain
def get_key(provider: str = "anthropic") -> str | None:
    try:
        import keyring

        return keyring.get_password(KEYRING_SERVICE, KEYRING_USERS[provider])
    except Exception:
        return None


def set_key(value: str, provider: str = "anthropic") -> None:
    import keyring

    keyring.set_password(KEYRING_SERVICE, KEYRING_USERS[provider], value)


def delete_key(provider: str = "anthropic") -> None:
    import keyring
    from keyring.errors import PasswordDeleteError

    with contextlib.suppress(PasswordDeleteError):
        keyring.delete_password(KEYRING_SERVICE, KEYRING_USERS[provider])


# ----------------------------------------------------------------------------- HTTP helpers
def _request(
    url: str, body: dict[str, Any] | None = None, headers: dict[str, str] | None = None, method: str = "POST"
) -> urllib.request.Request:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    return urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json", **(headers or {})}, method=method
    )


def _http_error(exc: urllib.error.HTTPError, who: str, model: str) -> ProviderError:
    detail = exc.read().decode("utf-8", "replace")[:300]
    if exc.code in (401, 403):
        return ProviderError(
            f"{who} rejected the key. Check it in the assistant settings.", "invalid_key", "open_settings"
        )
    if exc.code == 429:
        return ProviderError(
            f"{who} is rate-limited right now. Try again in a minute, or switch to a local model.",
            "rate_limited",
            "switch_local",
        )
    if exc.code == 404 or "not found" in detail.lower():
        return ProviderError(f"The model '{model}' is not available on {who}.", "model_missing", "pull_model")
    return ProviderError(f"{who} returned {exc.code}: {detail}", "error", "retry")


def _offline(who: str, url: str) -> ProviderError:
    return ProviderError(f"{who} is not reachable at {url}. Is it running?", "offline", "open_settings")


def _lines(resp: Any, cancel: threading.Event | None) -> Iterator[str]:
    for raw in resp:
        check_cancel(cancel)
        line = raw.decode("utf-8", "replace").strip()
        if line:
            yield line


def _tool_specs(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]},
        }
        for t in tools
    ]


def _args(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw or "{}")
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


# ----------------------------------------------------------------------------- Ollama
class OllamaProvider:
    name = "ollama"

    def __init__(
        self, model: str, url: str = DEFAULT_OLLAMA_URL, timeout: float = 180.0, temperature: float = 0.0
    ) -> None:
        self.model = model
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.temperature = temperature
        self.leaves_machine = leaves_machine(self.url)

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            with urllib.request.urlopen(_request(self.url + path, body), timeout=self.timeout) as resp:
                data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
                return data
        except urllib.error.HTTPError as exc:
            raise _http_error(exc, "Ollama", self.model) from exc
        except TimeoutError as exc:
            raise ProviderError("Ollama took too long to answer.", "timeout", "retry") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise _offline("Ollama", self.url) from exc

    def list_models(self) -> list[str]:
        try:
            with urllib.request.urlopen(self.url + "/api/tags", timeout=5) as resp:
                return [m["name"] for m in json.loads(resp.read().decode("utf-8")).get("models", [])]
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise _offline("Ollama", self.url) from exc

    models = list_models  # older name

    def health(self) -> dict[str, Any]:
        start = time.perf_counter()
        try:
            names = self.list_models()
        except ProviderError as exc:
            return {"status": "offline", "detail": str(exc), "code": exc.code}
        ms = round((time.perf_counter() - start) * 1000)
        if self.model and self.model not in names and f"{self.model}:latest" not in names:
            detail = f"The model '{self.model}' is not downloaded yet."
            return {"status": "offline", "latency_ms": ms, "code": "model_missing", "detail": detail}
        return {"status": "slow" if ms > SLOW_MS else "connected", "latency_ms": ms}

    def capabilities(self) -> dict[str, Any]:
        """From Ollama's model card: context length and whether the model takes tools."""
        data = self._post("/api/show", {"model": self.model})
        info = data.get("model_info") or {}
        ctx = next((int(v) for k, v in info.items() if k.endswith(".context_length")), None)
        caps = data.get("capabilities")
        return {
            "context_window": ctx,
            "tools": ("tools" in caps) if isinstance(caps, list) else None,
            "structured": True,  # Ollama constrains output to a JSON schema with `format`
        }

    def _wire(self, system: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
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
        return wire

    def chat(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        on_text: TextCallback | None = None,
        cancel: threading.Event | None = None,
        schema: dict[str, Any] | None = None,
        temperature: float | None = None,
    ) -> Reply:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": self._wire(system, messages),
            "stream": True,
            "options": {"temperature": self.temperature if temperature is None else temperature},
        }
        if tools:
            body["tools"] = _tool_specs(tools)
        if schema is not None:
            body["format"] = schema
        text: list[str] = []
        calls: list[dict[str, Any]] = []
        stop = ""
        try:
            with urllib.request.urlopen(_request(self.url + "/api/chat", body), timeout=self.timeout) as resp:
                for line in _lines(resp, cancel):
                    chunk = json.loads(line)
                    message = chunk.get("message") or {}
                    piece = message.get("content") or ""
                    if piece:
                        text.append(piece)
                        if on_text:
                            on_text(piece)
                    for c in message.get("tool_calls") or []:
                        fn = c.get("function", {})
                        call_id = f"call_{len(messages)}_{len(calls)}"
                        calls.append(
                            {"id": call_id, "name": fn.get("name", ""), "args": _args(fn.get("arguments"))}
                        )
                    if chunk.get("done"):
                        stop = chunk.get("done_reason", "")
        except urllib.error.HTTPError as exc:
            err = _http_error(exc, "Ollama", self.model)
            if tools and exc.code == 400 and "does not support tools" in str(err):
                raise ProviderError(str(err), "no_tools") from exc
            raise err from exc
        except TimeoutError as exc:
            raise ProviderError("Ollama took too long to answer.", "timeout", "retry") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise _offline("Ollama", self.url) from exc
        return Reply(text="".join(text), tool_calls=calls, stop=stop)


# ----------------------------------------------------------------------------- OpenAI-compatible
class OpenAICompatibleProvider:
    """Any server speaking the OpenAI chat-completions protocol: llama.cpp's server, LM Studio, vLLM, or an
    online API. The optional key comes from the OS keychain."""

    name = "openai"

    def __init__(
        self,
        model: str,
        url: str = DEFAULT_OPENAI_URL,
        timeout: float = 180.0,
        temperature: float = 0.0,
        max_tokens: int = 2048,
        api_key: str | None = None,
    ) -> None:
        self.model = model
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.leaves_machine = leaves_machine(self.url)
        self._key = api_key if api_key is not None else get_key("openai")
        self.label = urllib.parse.urlparse(self.url).hostname or self.url

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._key}"} if self._key else {}

    def list_models(self) -> list[str]:
        req = _request(self.url + "/models", None, self._headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise _http_error(exc, self.label, self.model) from exc
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise _offline("No OpenAI-compatible server", self.url) from exc
        return [str(m.get("id")) for m in data.get("data", []) if m.get("id")]

    def health(self) -> dict[str, Any]:
        start = time.perf_counter()
        try:
            names = self.list_models()
        except ProviderError as exc:
            return {"status": "offline", "detail": str(exc), "code": exc.code}
        ms = round((time.perf_counter() - start) * 1000)
        if self.model and names and self.model not in names:
            detail = f"The server does not offer '{self.model}'."
            return {"status": "offline", "latency_ms": ms, "code": "model_missing", "detail": detail}
        return {"status": "slow" if ms > SLOW_MS else "connected", "latency_ms": ms}

    def capabilities(self) -> dict[str, Any]:
        """Context length where the server reports it (llama.cpp ``/props``, LM Studio ``/api/v0``). Tool
        support is found out on the first call: a server that rejects tools switches to JSON mode."""
        ctx: int | None = None
        base = self.url[: -len("/v1")] if self.url.endswith("/v1") else self.url
        for probe in (base + "/props", base + "/api/v0/models/" + urllib.parse.quote(self.model)):
            try:
                with urllib.request.urlopen(_request(probe, None, self._headers(), "GET"), timeout=3) as r:
                    data = json.loads(r.read().decode("utf-8"))
            except (urllib.error.URLError, TimeoutError, OSError, ValueError):
                continue
            settings = data.get("default_generation_settings") or {}
            value = settings.get("n_ctx") or data.get("n_ctx") or data.get("max_context_length")
            if value:
                ctx = int(value)
                break
        return {"context_window": ctx, "tools": None, "structured": True}

    def _wire(self, system: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        wire: list[dict[str, Any]] = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "assistant":
                msg: dict[str, Any] = {"role": "assistant", "content": m.get("content") or ""}
                if m.get("tool_calls"):
                    msg["tool_calls"] = [
                        {
                            "id": c["id"],
                            "type": "function",
                            "function": {"name": c["name"], "arguments": json.dumps(c["args"])},
                        }
                        for c in m["tool_calls"]
                    ]
                wire.append(msg)
            elif m["role"] == "tool":
                wire.append({"role": "tool", "tool_call_id": m["id"], "content": m["content"]})
            else:
                wire.append({"role": "user", "content": m["content"]})
        return wire

    def chat(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        on_text: TextCallback | None = None,
        cancel: threading.Event | None = None,
        schema: dict[str, Any] | None = None,
        temperature: float | None = None,
    ) -> Reply:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": self._wire(system, messages),
            "stream": True,
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens,
        }
        if tools:
            body["tools"] = _tool_specs(tools)
        if schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": schema, "strict": True},
            }
        text: list[str] = []
        calls: dict[int, dict[str, Any]] = {}
        stop = ""
        try:
            req = _request(self.url + "/chat/completions", body, self._headers())
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                for line in _lines(resp, cancel):
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    chunk = json.loads(payload)
                    choice = (chunk.get("choices") or [{}])[0]
                    delta = choice.get("delta") or {}
                    piece = delta.get("content") or ""
                    if piece:
                        text.append(piece)
                        if on_text:
                            on_text(piece)
                    for tc in delta.get("tool_calls") or []:
                        slot = calls.setdefault(int(tc.get("index", 0)), {"id": "", "name": "", "args": ""})
                        slot["id"] = tc.get("id") or slot["id"]
                        fn = tc.get("function") or {}
                        slot["name"] += fn.get("name") or ""
                        slot["args"] += fn.get("arguments") or ""
                    stop = choice.get("finish_reason") or stop
        except urllib.error.HTTPError as exc:
            err = _http_error(exc, self.label, self.model)
            if tools and exc.code in (400, 422) and "tool" in str(err).lower():
                raise ProviderError(str(err), "no_tools") from exc
            raise err from exc
        except TimeoutError as exc:
            raise ProviderError(f"{self.label} took too long to answer.", "timeout", "retry") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise _offline("No OpenAI-compatible server", self.url) from exc
        tool_calls = [
            {"id": c["id"] or f"call_{len(messages)}_{i}", "name": c["name"], "args": _args(c["args"])}
            for i, c in sorted(calls.items())
        ]
        return Reply(text="".join(text), tool_calls=tool_calls, stop=stop)


# ----------------------------------------------------------------------------- Claude
class AnthropicProvider:
    """Claude through the official Anthropic SDK, with the key from the OS keychain."""

    name = "anthropic"
    leaves_machine = True

    def __init__(
        self, model: str = DEFAULT_CLAUDE_MODEL, api_key: str | None = None, max_tokens: int = 16000
    ) -> None:
        import anthropic

        key = api_key or get_key("anthropic")
        if not key:
            raise ProviderError(
                "No Claude API key is stored. Add one in the assistant settings.",
                "invalid_key",
                "open_settings",
            )
        self.model = model
        self.max_tokens = max_tokens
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

    def _errors(self, call: Callable[[], Any]) -> Any:
        a = self._anthropic
        try:
            return call()
        except a.AuthenticationError as exc:
            raise ProviderError(
                "The Claude API key was rejected. Check it in the assistant settings.",
                "invalid_key",
                "open_settings",
            ) from exc
        except a.RateLimitError as exc:
            raise ProviderError(
                "Claude is rate-limited right now. Try again in a minute, or switch to a local model.",
                "rate_limited",
                "switch_local",
            ) from exc
        except a.NotFoundError as exc:
            raise ProviderError(
                f"The model '{self.model}' is not available.", "model_missing", "open_settings"
            ) from exc
        except a.APITimeoutError as exc:
            raise ProviderError("Claude took too long to answer.", "timeout", "retry") from exc
        except a.APIConnectionError as exc:
            raise ProviderError(
                "Claude could not be reached. Check the internet connection, or switch to a local model.",
                "offline",
                "switch_local",
            ) from exc
        except a.APIStatusError as exc:
            raise ProviderError(
                f"Claude returned an error ({exc.status_code}): {exc.message}", "error", "retry"
            ) from exc

    def list_models(self) -> list[str]:
        names: list[str] = self._errors(lambda: [m.id for m in self.client.models.list()])
        return names

    def health(self) -> dict[str, Any]:
        start = time.perf_counter()
        try:
            self._errors(lambda: self.client.models.retrieve(self.model))
        except ProviderError as exc:
            return {"status": "offline", "detail": str(exc), "code": exc.code}
        ms = round((time.perf_counter() - start) * 1000)
        return {"status": "slow" if ms > SLOW_MS else "connected", "latency_ms": ms}

    def capabilities(self) -> dict[str, Any]:
        """From the Models API: context window and structured-output support."""
        m = self._errors(lambda: self.client.models.retrieve(self.model))
        caps = m.capabilities
        structured = bool(caps["structured_outputs"]["supported"]) if isinstance(caps, dict) else None
        return {"context_window": m.max_input_tokens, "tools": True, "structured": structured}

    def chat(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        on_text: TextCallback | None = None,
        cancel: threading.Event | None = None,
        schema: dict[str, Any] | None = None,
        temperature: float | None = None,
    ) -> Reply:
        request: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": self._wire(messages),
            "tools": [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "input_schema": t["input_schema"],
                    "eager_input_streaming": True,
                }
                for t in tools
            ],
            "output_config": {"effort": "medium"},
            # if Claude declines, the API retries on a fallback model chosen by refusal category
            "betas": ["server-side-fallback-2026-07-01"],
            "fallbacks": "default",
        }

        def run() -> Any:
            with self.client.beta.messages.stream(**request) as stream:
                for event in stream:
                    check_cancel(cancel)
                    if event.type == "text" and on_text:
                        on_text(event.text)
                return stream.get_final_message()

        try:
            resp = self._errors(run)
        except ValueError as exc:  # a tool input that is not JSON at all (eager input streaming)
            raise ProviderError("Claude sent an unreadable tool call.", "error", "retry") from exc
        if resp.stop_reason == "refusal":
            raise ProviderError("Claude declined this request.", "refused")
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [
            {"id": b.id, "name": b.name, "args": dict(b.input or {})}
            for b in resp.content
            if b.type == "tool_use"
        ]
        if resp.stop_reason == "max_tokens" and calls:
            raise ProviderError("Claude's answer was cut off in the middle of a tool call.", "error", "retry")
        native = [b.model_dump(exclude_none=True) for b in resp.content]
        return Reply(text=text, tool_calls=calls, native=native, stop=str(resp.stop_reason))


def make_provider(settings: dict[str, Any]) -> Any:
    """The configured provider, or ``None`` when AI is off (provider "off" or mode "off")."""
    kind = "off" if settings.get("ai_mode") == "off" else settings.get("provider", "off")
    temperature = float(settings.get("temperature_actions") or 0)
    timeout = float(settings.get("timeout_s") or 180)
    if kind == "ollama":
        return OllamaProvider(
            settings.get("ollama_model") or "qwen2.5:7b",
            settings.get("ollama_url") or DEFAULT_OLLAMA_URL,
            timeout=timeout,
            temperature=temperature,
        )
    if kind == "openai":
        return OpenAICompatibleProvider(
            settings.get("openai_model") or "",
            settings.get("openai_url") or DEFAULT_OPENAI_URL,
            timeout=timeout,
            temperature=temperature,
            max_tokens=int(settings.get("max_tokens") or 2048),
        )
    if kind == "anthropic":  # legacy entry: the interface now offers OpenCode instead
        return AnthropicProvider(settings.get("anthropic_model") or DEFAULT_CLAUDE_MODEL)
    if kind == "opencode":
        from statflow_core.guide.opencode import shared

        return shared(settings)
    return None
