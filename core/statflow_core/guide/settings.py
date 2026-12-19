"""Guide settings in the user's data folder. The API key is never stored here (OS keychain only)."""

from __future__ import annotations

import json
from typing import Any

from statflow_core import paths
from statflow_core.guide.providers import DEFAULT_CLAUDE_MODEL, DEFAULT_OLLAMA_URL

DEFAULTS: dict[str, Any] = {
    "provider": "off",  # off | ollama | anthropic
    "ollama_url": DEFAULT_OLLAMA_URL,
    "ollama_model": "qwen2.5:7b",
    "anthropic_model": DEFAULT_CLAUDE_MODEL,
    "auto_approve": False,  # plans wait for the user's approval by default (§9)
    "allow_rows": False,  # the model gets metadata and summaries only
}
FORBIDDEN = {"api_key", "key", "token", "secret"}


def _file() -> Any:
    return paths.user_data_dir() / "guide" / "settings.json"


def load() -> dict[str, Any]:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}


def save(changes: dict[str, Any]) -> dict[str, Any]:
    if FORBIDDEN & set(changes):
        raise ValueError("Keys are stored in the OS keychain, not in settings.")
    current = load()
    current.update({k: v for k, v in changes.items() if k in DEFAULTS})
    if current["provider"] not in ("off", "ollama", "anthropic"):
        raise ValueError("provider must be off, ollama or anthropic")
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current
