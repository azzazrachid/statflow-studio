"""Guide settings in the user's data folder. The API key is never stored here (OS keychain only)."""

from __future__ import annotations

import json
from typing import Any

from statflow_core import paths
from statflow_core.guide.providers import DEFAULT_CLAUDE_MODEL, DEFAULT_OLLAMA_URL, DEFAULT_OPENAI_URL

# opencode: the interface's hosted/local gateway (OpenCode signs in to models itself). openai and
# anthropic are legacy values still accepted from older settings files but no longer offered.
PROVIDERS = ("off", "ollama", "opencode", "openai", "anthropic")
TOOL_MODES = ("auto", "tools", "json", "parser")
DEFAULTS: dict[str, Any] = {
    "provider": "off",  # off | ollama | openai (any OpenAI-compatible server) | anthropic
    "ollama_url": DEFAULT_OLLAMA_URL,
    "ollama_model": "qwen2.5:7b",
    "openai_url": DEFAULT_OPENAI_URL,
    "openai_model": "",
    "anthropic_model": DEFAULT_CLAUDE_MODEL,
    "temperature_actions": 0.0,  # brief §3.2: 0 for actions
    "temperature_explain": 0.3,  # and 0.3 for explanations
    "max_tokens": 2048,
    "timeout_s": 180,
    "tool_mode": "auto",  # auto: tool calling if the model has it, else JSON output, else StatFlow's rules
    "auto_approve": False,  # plans wait for the user's approval by default (§9)
    "allow_rows": False,  # the model gets metadata and summaries only
    # code workspace agent (ADR 0029): OpenCode is an optional external tool
    "opencode_path": "",  # empty: look on the PATH
    "opencode_model": "",  # e.g. ollama/qwen2.5:7b or opencode/deepseek-v4.1-flash-free
    "opencode_hosted_consent": False,  # the user agreed that hosted models receive the agent's requests
    # multi-agent configuration (plan Stage 3, guide/agents/config.py)
    "ai_mode": "single",  # off (no model anywhere) | single (one assistant model) | multi (agents debate)
    "agents_preset": "balanced",  # fast | balanced | rigorous
    "agent_models": {},  # role -> {"provider": "", "model": ""}; empty provider = same as the assistant
}
AGENT_ROLES = ("data_analyst", "methodologist", "econometrician", "critical_reviewer")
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
    changes = {k: v for k, v in changes.items() if k not in ("has_key", "has_keys")}  # read-only fields
    if any(word in k.lower() for k in changes for word in FORBIDDEN | {"password"}):
        raise ValueError("Keys are stored in the OS keychain, not in settings.")
    current = load()
    current.update({k: v for k, v in changes.items() if k in DEFAULTS})
    if current["provider"] not in PROVIDERS:
        raise ValueError("provider must be one of " + ", ".join(PROVIDERS))
    if current["tool_mode"] not in TOOL_MODES:
        raise ValueError("tool_mode must be one of " + ", ".join(TOOL_MODES))
    if current["ai_mode"] not in ("off", "single", "multi"):
        raise ValueError("ai_mode must be off, single or multi")
    if current["agents_preset"] not in ("fast", "balanced", "rigorous"):
        raise ValueError("agents_preset must be fast, balanced or rigorous")
    models = current["agent_models"]
    if not isinstance(models, dict):
        raise ValueError("agent_models must map roles to a provider and model")
    clean: dict[str, dict[str, str]] = {}
    for role, value in models.items():
        if role not in AGENT_ROLES or not isinstance(value, dict):
            raise ValueError(f"agent_models: unknown role {role!r}")
        kind, model = str(value.get("provider", "")), str(value.get("model", ""))[:200]
        if kind not in ("", *PROVIDERS):
            raise ValueError("agent_models: provider must be one of " + ", ".join(PROVIDERS))
        if kind:
            clean[role] = {"provider": kind, "model": model}
    current["agent_models"] = clean
    for key, low, high in (
        ("temperature_actions", 0, 2),
        ("temperature_explain", 0, 2),
        ("max_tokens", 64, 200000),
        ("timeout_s", 5, 3600),
    ):
        value = float(current[key])
        if not low <= value <= high:
            raise ValueError(f"{key} must be between {low} and {high}")
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current
