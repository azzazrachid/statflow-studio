"""OpenCode as the workspace's optional coding agent (ADR 0029), driven over ACP on stdin/stdout.

- Optional: StatFlow looks for ``opencode`` (settings path or PATH) and never ships or downloads it itself.
- Isolated: OpenCode's config, data, cache and state live in StatFlow's data folder (``XDG_*``), so the
  user's own OpenCode setup is neither read nor changed.
- Every file change and command needs the user's approval: StatFlow writes ``edit``, ``write`` and
  ``shell`` rules set to ``ask`` and turns each ``session/request_permission`` into an approval card.
  "Allow always" is never offered. Data files cannot be read unless the sharing level allows rows.
- Hosted models need the user's consent first; free models are shown with their data terms.
- Started on first use, stopped after a few idle minutes so its memory (0.4–0.6 GB measured) is returned.
"""

from __future__ import annotations

import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from statflow_core.paths import user_data_dir

PROTOCOL_VERSION = 1
TESTED = ("2.6",)  # OpenCode versions this adapter was tested with (major.minor)
# Older versions read another config format: the "ask" rules could be ignored and files written without
# approval, so they are refused. Later 2.x versions run with an "untested" notice.
MIN_VERSION = (2, 6)


def _version(text: str) -> tuple[int, ...]:
    parts = []
    for piece in text.split(".")[:3]:
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


IDLE_SECONDS = 5 * 60
PERMISSION_TIMEOUT = 10 * 60
DATA_FILES = (
    "*.csv",
    "*.tsv",
    "*.xlsx",
    "*.xls",
    "*.sav",
    "*.dta",
    "*.parquet",
    "*.sqlite",
    "*.db",
    ".statflow/*",
)

# Free OpenCode models whose official terms (opencode.ai docs, console/models, "Privacy", read 2026-12-20)
# do not list an exception to "zero retention, no training". Re-check this list for each StatFlow release.
ZERO_RETENTION_FREE = ("deepseek-v4.1-flash-free", "hy4-flash-free", "mimo-v2.6-flash-free")
TERMS_CHECKED = "2026-12-20"


def model_terms(model_id: str) -> str:
    """``local`` (stays on this PC), ``zero_retention`` (hosted, no retention or training per the official
    terms) or ``check_terms`` (hosted; may be retained or used for training: see the provider's terms)."""
    provider, _, name = model_id.partition("/")
    if provider in ("ollama", "lmstudio"):
        return "local"
    if provider == "opencode" and name in ZERO_RETENTION_FREE:
        return "zero_retention"
    return "check_terms"


def parse_version(output: str) -> str:
    """The version in ``opencode --version`` output, ignoring colour codes (``\x1b[2mv\x1b[0m2.6.6``)."""
    clean = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", output)
    m = re.search(r"(\d+\.\d+(?:\.\d+)?[0-9A-Za-z.+-]*)", clean)
    return m.group(1) if m else ""


def find_opencode(path: str = "") -> dict[str, Any]:
    exe = path if path and Path(path).is_file() else shutil.which("opencode")
    if not exe:
        return {"found": False}
    try:
        out = subprocess.run(
            [exe, "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            env={**os.environ, "NO_COLOR": "1"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {"found": False, "path": exe}
    version = parse_version(out)
    v = _version(version)
    return {
        "found": True,
        "path": exe,
        "version": version,
        "tested": version.startswith(TESTED),
        "supported": v[:1] == (MIN_VERSION[0],) and v[:2] >= MIN_VERSION,
    }


def isolated_env(base: Path | None = None) -> dict[str, str]:
    root = base or user_data_dir() / "opencode"
    env = dict(os.environ)
    for var, sub in (
        ("XDG_CONFIG_HOME", "config"),
        ("XDG_DATA_HOME", "data"),
        ("XDG_CACHE_HOME", "cache"),
        ("XDG_STATE_HOME", "state"),
    ):
        (root / sub).mkdir(parents=True, exist_ok=True)
        env[var] = str(root / sub)
    # OpenCode's own global config inside the isolated folder: no update checks, no sharing
    cfg = root / "config" / "opencode"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "opencode.json").write_text(
        json.dumps({"update": "disable", "share": "disabled"}), encoding="utf-8"
    )
    return env


def workspace_config(model: str, allow_data: bool) -> dict[str, Any]:
    rules: list[dict[str, str]] = [
        {"action": action, "resource": "*", "effect": "ask"} for action in ("edit", "write", "shell")
    ]
    # the agent may not loosen its own rules
    rules += [{"action": a, "resource": "opencode.json*", "effect": "deny"} for a in ("edit", "write")]
    if not allow_data:
        rules += [{"action": "read", "resource": pattern, "effect": "deny"} for pattern in DATA_FILES]
    cfg: dict[str, Any] = {
        "$schema": "https://opencode.ai/config.json",
        "share": "disabled",
        "permissions": rules,
    }
    if model:
        cfg["model"] = model
    return cfg


@dataclass
class Permission:
    id: Any
    kind: str
    title: str
    detail: Any
    options: list[dict[str, Any]]
    decided: threading.Event = field(default_factory=threading.Event)
    choice: str = "reject_once"


class AgentError(RuntimeError):
    pass


class AgentSession:
    """One OpenCode process for one workspace folder."""

    def __init__(
        self,
        exe: str,
        folder: Path,
        model: str,
        allow_data: bool,
        env: dict[str, str],
        command: list[str] | None = None,  # tests run a fake ACP server
    ) -> None:
        self.exe, self.folder, self.model = exe, folder, model
        (folder / "opencode.jsonc").write_text(
            json.dumps(workspace_config(model, allow_data), indent=2), encoding="utf-8"
        )
        self.proc = subprocess.Popen(
            command or [exe, "acp"],
            cwd=folder,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.lock = threading.Lock()
        self.next_id = 0
        self.replies: dict[int, queue.Queue[dict[str, Any]]] = {}
        self.events: queue.Queue[dict[str, Any]] | None = None
        self.permissions: dict[str, Permission] = {}
        self.last_used = time.monotonic()
        threading.Thread(target=self._read, daemon=True, name="opencode-acp").start()
        init = self.call("initialize", {"protocolVersion": PROTOCOL_VERSION, "clientCapabilities": {}}, 120)
        if init.get("protocolVersion") != PROTOCOL_VERSION:
            self.stop()
            raise AgentError(
                f"OpenCode speaks ACP version {init.get('protocolVersion')}, StatFlow expects 1."
            )
        new = self.call("session/new", {"cwd": str(folder), "mcpServers": []}, 120)
        self.session_id = new["sessionId"]
        self.models = [
            {"id": o["value"], "name": o.get("name", o["value"]), "terms": model_terms(o["value"])}
            for opt in new.get("configOptions", [])
            if opt.get("id") == "model"
            for o in opt.get("options", [])
        ]

    @property
    def running(self) -> bool:
        return self.proc.poll() is None

    def _send(self, msg: dict[str, Any]) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def call(self, method: str, params: dict[str, Any], timeout: float = 600) -> dict[str, Any]:
        with self.lock:
            self.next_id += 1
            rid = self.next_id
            box: queue.Queue[dict[str, Any]] = queue.Queue()
            self.replies[rid] = box
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        try:
            msg = box.get(timeout=timeout)
        except queue.Empty as exc:
            raise AgentError(f"OpenCode did not answer '{method}' within {int(timeout)} s.") from exc
        finally:
            self.replies.pop(rid, None)
        if "error" in msg:
            raise AgentError(str(msg["error"].get("message", msg["error"])))
        result: dict[str, Any] = msg.get("result") or {}
        return result

    def _emit(self, event: dict[str, Any]) -> None:
        if self.events is not None:
            self.events.put(event)

    def _read(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            method = msg.get("method")
            if method is None and msg.get("id") in self.replies:
                self.replies[msg["id"]].put(msg)
            elif method == "session/update":
                self._update(msg["params"].get("update", {}))
            elif method == "session/request_permission":
                self._permission(msg)
            elif method is not None and "id" in msg:  # a client method we do not offer
                self._send(
                    {
                        "jsonrpc": "2.0",
                        "id": msg["id"],
                        "error": {"code": -32601, "message": f"{method} is not supported by StatFlow"},
                    }
                )
        self._emit({"type": "stopped"})

    def _update(self, u: dict[str, Any]) -> None:
        kind = u.get("sessionUpdate")
        if kind == "agent_message_chunk":
            self._emit({"type": "text", "text": (u.get("content") or {}).get("text", "")})
        elif kind == "tool_call":
            self._emit(
                {
                    "type": "tool",
                    "id": u.get("toolCallId"),
                    "title": u.get("title", ""),
                    "kind": u.get("kind", ""),
                    "status": u.get("status", "pending"),
                }
            )
        elif kind == "tool_call_update":
            self._emit({"type": "tool_update", "id": u.get("toolCallId"), "status": u.get("status", "")})
        elif kind == "usage_update":
            self._emit({"type": "usage", "usage": u})

    def _permission(self, msg: dict[str, Any]) -> None:
        params = msg.get("params", {})
        tool = params.get("toolCall", {})
        options = [o for o in params.get("options", []) if o.get("kind") != "allow_always"]
        key = f"p{msg['id']}"
        perm = Permission(
            msg["id"],
            tool.get("kind", ""),
            self._relative(tool.get("title", "")),
            self._relative(tool.get("rawInput") or tool.get("content")),
            options,
        )
        self.permissions[key] = perm
        self._emit(
            {"type": "permission", "id": key, "kind": perm.kind, "title": perm.title, "detail": perm.detail}
        )

        def wait() -> None:
            perm.decided.wait(PERMISSION_TIMEOUT)  # no answer means no
            wanted = "allow_once" if perm.choice == "allow_once" else "reject_once"
            option = next((o for o in options if o.get("kind") == wanted), None) or next(
                (o for o in options if str(o.get("kind", "")).startswith("reject")),
                options[-1] if options else None,
            )
            if option is not None:
                self._send(
                    {
                        "jsonrpc": "2.0",
                        "id": perm.id,
                        "result": {"outcome": {"outcome": "selected", "optionId": option["optionId"]}},
                    }
                )
            else:
                self._send({"jsonrpc": "2.0", "id": perm.id, "result": {"outcome": {"outcome": "cancelled"}}})
            self.permissions.pop(key, None)
            self._emit({"type": "permission_done", "id": key, "allowed": wanted == "allow_once"})

        threading.Thread(target=wait, daemon=True).start()

    def _relative(self, value: Any) -> Any:
        """Paths inside the workspace shown relative to it (shorter, and no user name in the card)."""
        if isinstance(value, str):
            for root in {str(self.folder), str(self.folder.resolve())}:
                for form in (root, root.replace("\\", "/")):
                    if value.startswith(form):
                        return value[len(form) :].lstrip("\\/") or "."
            return value
        if isinstance(value, dict):
            return {
                k: self._relative(v) if k in ("path", "filePath", "file", "cwd") else v
                for k, v in value.items()
            }
        return value

    def decide(self, key: str, allow: bool) -> bool:
        perm = self.permissions.get(key)
        if perm is None:
            return False
        perm.choice = "allow_once" if allow else "reject_once"
        perm.decided.set()
        return True

    def prompt(self, text: str, events: queue.Queue[dict[str, Any]], timeout: float = 1800) -> dict[str, Any]:
        """Run one request; events (text, tools, permissions, usage) go to ``events`` as they happen."""
        self.events = events
        self.last_used = time.monotonic()
        try:
            result = self.call(
                "session/prompt",
                {"sessionId": self.session_id, "prompt": [{"type": "text", "text": text}]},
                timeout,
            )
        finally:
            self.last_used = time.monotonic()
        return result

    def cancel(self) -> None:
        for key in list(self.permissions):
            self.decide(key, False)
        self._send({"jsonrpc": "2.0", "method": "session/cancel", "params": {"sessionId": self.session_id}})

    def stop(self) -> None:
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
            self.proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()


class Agents:
    """Agent sessions by workspace id; idle ones are stopped to return their memory."""

    def __init__(self) -> None:
        self.sessions: dict[str, AgentSession] = {}
        self.lock = threading.Lock()
        threading.Thread(target=self._reap, daemon=True, name="opencode-reaper").start()

    def get(self, ws_id: str, exe: str, folder: Path, model: str, allow_data: bool) -> AgentSession:
        with self.lock:
            s = self.sessions.get(ws_id)
            if s is not None and s.running and s.model == model:
                return s
            if s is not None:
                s.stop()
            s = AgentSession(exe, folder, model, allow_data, isolated_env())
            self.sessions[ws_id] = s
            return s

    def stop(self, ws_id: str) -> None:
        with self.lock:
            s = self.sessions.pop(ws_id, None)
        if s is not None:
            s.stop()

    def _reap(self) -> None:
        while True:
            time.sleep(30)
            for ws_id, s in list(self.sessions.items()):
                if not s.permissions and time.monotonic() - s.last_used > IDLE_SECONDS and s.events is None:
                    self.stop(ws_id)


AGENTS = Agents()
