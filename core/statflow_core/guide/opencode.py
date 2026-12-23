"""OpenCode as the assistant's model provider (Stage 7 of the next phase): one isolated ACP process.

OpenCode is the single gateway to hosted and local models: the user signs in to OpenCode once
(``opencode auth``) or points it at Ollama, and StatFlow talks to it over ACP (the same protocol the code
workspace uses, ADR 0029). No API key passes through StatFlow for this provider.

- Isolated: OpenCode's own config, data, cache and state live under StatFlow's data folder.
- Read-only chat: the assistant only writes text (node changes go through StatFlow's validated change
  sets), and every permission request is answered "no".
- Started on first use and stopped after a few idle minutes, so its memory is returned.
"""

from __future__ import annotations

import atexit
import queue
import threading
import time
from pathlib import Path
from typing import Any

from statflow_core.paths import user_data_dir
from statflow_core.workspace.agent import AgentError, AgentSession, find_opencode, isolated_env, model_terms

IDLE_SECONDS = 5 * 60


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            str(part.get("text", ""))
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        )
    return "" if content is None else str(content)


def render(system: str, messages: list[dict[str, Any]]) -> str:
    """The conversation as one prompt (ACP carries text only)."""
    lines = [system, ""]
    for m in messages:
        role = m.get("role", "user")
        lines.append(f"[{role}]")
        text = _text_of(m.get("content"))
        if text:
            lines.append(text)
        for call in m.get("tool_calls") or []:
            lines.append(f"(called {call.get('name')} with {call.get('args')})")
        lines.append("")
    return "\n".join(lines).strip()


class OpenCodeProvider:
    """The ``Provider`` interface backed by one OpenCode ACP session."""

    name = "opencode"

    def __init__(
        self,
        model: str = "",
        path: str = "",
        *,
        command: list[str] | None = None,  # tests run a fake ACP server
        folder: Path | None = None,
        timeout: float = 600.0,
    ) -> None:
        self.model = model
        self._path, self._command, self._folder = path, command, folder
        self.timeout = timeout
        self._lock = threading.Lock()
        self._session: AgentSession | None = None
        self._last_used = 0.0

    @property
    def leaves_machine(self) -> bool:
        return model_terms(self.model) != "local"

    @property
    def url(self) -> str:
        return ""

    def capabilities(self) -> dict[str, Any]:
        # text only through ACP: the Guide uses its JSON mode (which works for any chat model)
        return {"context_window": None, "tools": False, "structured": True}

    def list_models(self) -> list[str]:
        """The models OpenCode offers (read from its ACP session)."""
        from statflow_core.guide.providers import ProviderError

        try:
            session = self._ensure()
        except (AgentError, OSError) as exc:
            raise ProviderError(str(exc), "offline") from exc
        return [str(m["id"]) for m in session.models]

    def health(self) -> dict[str, Any]:
        from statflow_core.guide.providers import SLOW_MS

        start = time.perf_counter()
        try:
            session = self._ensure()
        except (AgentError, OSError) as exc:
            return {"status": "offline", "detail": str(exc), "code": "offline"}
        ms = round((time.perf_counter() - start) * 1000)
        names = [str(m["id"]) for m in session.models]
        if self.model and names and self.model not in names:
            return {
                "status": "offline",
                "latency_ms": ms,
                "code": "model_missing",
                "detail": f"The model '{self.model}' is not offered by OpenCode.",
            }
        return {"status": "slow" if ms > SLOW_MS else "connected", "latency_ms": ms}

    def _open(self) -> AgentSession:
        if self._command is not None:
            path = str(self._command[0])
        else:
            found = find_opencode(self._path)
            if not found.get("found"):
                raise AgentError("OpenCode was not found. Install it or set its path in AI settings.")
            if not found.get("supported", True):
                raise AgentError(
                    f"OpenCode {found.get('version') or '?'} is too old: version 2.6 or newer is required. "
                    "Update OpenCode."
                )
            path = str(found["path"])
        folder = self._folder or user_data_dir() / "guide" / "opencode-chat"
        folder.mkdir(parents=True, exist_ok=True)
        # AgentSession writes its own config: edit/write/shell = ask (always answered "no" below) and
        # data-file reads denied. Nothing is ever allowed from here.
        return AgentSession(
            path,
            folder,
            self.model,
            False,  # never allow data files: the assistant sends facts as text
            isolated_env(),
            command=self._command,
        )

    def _ensure(self) -> AgentSession:
        with self._lock:
            if self._session is not None and (
                not self._session.running or time.monotonic() - self._last_used > IDLE_SECONDS
            ):
                self._session.stop()
                self._session = None
            if self._session is None:
                self._session = self._open()
            return self._session

    def stop(self) -> None:
        with self._lock:
            if self._session is not None:
                self._session.stop()
                self._session = None

    def chat(
        self,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        schema: dict[str, Any] | None = None,
        temperature: float | None = None,
        cancel: threading.Event | None = None,
    ) -> Any:
        from statflow_core.guide.providers import Reply

        _ = (tools, schema, temperature)  # the JSON adapter already put its instructions in the messages
        session = self._ensure()
        events: queue.Queue[dict[str, Any]] = queue.Queue()
        texts: list[str] = []
        outcome: dict[str, Any] = {}

        def work() -> None:
            try:
                outcome["result"] = session.prompt(render(system, messages), events, self.timeout)
            except (AgentError, OSError) as exc:
                outcome["error"] = exc
            finally:
                events.put({"type": "end"})

        threading.Thread(target=work, daemon=True, name="opencode-chat").start()
        while True:
            event = events.get()
            kind = event.get("type")
            if kind == "end":
                break
            if kind == "text":
                texts.append(event.get("text", ""))
            elif kind == "permission":  # the assistant never runs tools: always refuse
                session.decide(event["id"], False)
            elif kind == "stopped":
                break
            if cancel is not None and cancel.is_set():
                session.cancel()
        with self._lock:
            self._last_used = time.monotonic()
        if "error" in outcome:
            raise outcome["error"]
        return Reply(text="".join(texts))


_PROVIDERS: list[OpenCodeProvider] = []


def shared(settings: dict[str, Any]) -> OpenCodeProvider:
    """One provider per model for the whole engine process (so the ACP process is reused across turns)."""
    model = str(settings.get("opencode_model") or "")
    for p in _PROVIDERS:
        if p.model == model:
            return p
    p = OpenCodeProvider(model, str(settings.get("opencode_path") or ""))
    _PROVIDERS.append(p)
    return p


@atexit.register
def _stop_all() -> None:
    for p in _PROVIDERS:
        p.stop()
