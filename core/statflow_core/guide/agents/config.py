"""Multi-agent configuration (plan Stage 3): modes, presets, a model per role, auto setup, estimates.

- **Modes** (setting ``ai_mode``): ``off`` (no model anywhere; StatFlow's rules only), ``single`` (default:
  one assistant model) and ``multi`` (opt-in: model agents also debate the method).
- **Presets** decide which model roles speak and how many rounds; the Assumption Checker and the Moderator
  are always StatFlow's own code, and the Advisor still has the final word (ADR 0028).
- **A model per role** (``agent_models``): any role may use another provider or model than the assistant,
  or none (rules only). Keys stay in the OS keychain; only provider ids and model names are stored.
- **Estimates** come from this PC's measured speed when debates have run (``agent_stats.json``), else from
  defaults measured on the development PC, and say which. Tokens are approximated from the real prompts
  (characters ÷ 4). Money is shown only for providers with published prices; local models cost nothing.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from statflow_core import paths

MODEL_ROLES = ("data_analyst", "methodologist", "econometrician", "critical_reviewer")
MODES = ("off", "single", "multi")


@dataclass(frozen=True)
class Preset:
    id: str
    rounds: int
    roles: tuple[str, ...]
    max_tokens: int  # output budget per message


PRESETS: dict[str, Preset] = {
    "fast": Preset("fast", 1, ("methodologist", "critical_reviewer"), 600),
    "balanced": Preset(
        "balanced", 2, ("data_analyst", "methodologist", "econometrician", "critical_reviewer"), 800
    ),
    "rigorous": Preset("rigorous", 3, MODEL_ROLES, 1000),
}

# Seconds per model call measured on the development PC (8 cores, 7.7 GB RAM, no GPU): qwen2.5:3b took
# 129-506 s for 4-12 calls (32-42 s per call; docs/research/agents_stage2_demo.md). Other sizes scale with
# the parameter count; graphics cards are taken as 5x faster. Cloud calls: 5-12 s (the OpenCode runs, ADR
# 0029). These are only defaults until this PC has its own measurements.
DEV_SECONDS_PER_BILLION = 12.0
GPU_SPEEDUP = 5.0
CLOUD_SECONDS = 8.0
OUTPUT_TOKENS = 350  # typical accepted message (claim under 120 words + JSON)

# Published API prices in USD per million tokens (input, output), checked 2026-12-21. Other cloud models:
# tokens only, unless the user enters prices.
PRICES: dict[str, tuple[float, float]] = {
    "anthropic:claude-opus-5-5": (4.0, 20.0),
    "anthropic:claude-sonnet-5-5": (2.0, 10.0),
    "anthropic:claude-haiku-5-5": (0.10, 0.50),
}
PRICES_CHECKED = "2026-12-21"


def _stats_file() -> Any:
    return paths.user_data_dir() / "guide" / "agent_stats.json"


def load_stats() -> dict[str, dict[str, float]]:
    try:
        data = json.loads(_stats_file().read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if isinstance(v, dict)}
    except (OSError, ValueError):
        return {}


def record(key: str, seconds: float, calls: int) -> None:
    """Remember the measured seconds per call of ``provider:model`` (running mean over the last runs)."""
    if calls <= 0 or seconds <= 0:
        return
    stats = load_stats()
    old = stats.get(key, {"per_call": 0.0, "runs": 0})
    runs = int(old["runs"])
    weight = min(runs, 4)  # the last ~5 runs count most
    per_call = (old["per_call"] * weight + seconds / calls) / (weight + 1)
    stats[key] = {"per_call": round(per_call, 2), "runs": runs + 1}
    path = _stats_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stats, indent=2), encoding="utf-8")


MODEL_FIELDS = {
    "ollama": "ollama_model",
    "opencode": "opencode_model",
    "openai": "openai_model",
    "anthropic": "anthropic_model",
}


def model_key(cfg: dict[str, Any]) -> str:
    kind = cfg.get("provider", "off")
    model = MODEL_FIELDS.get(kind)
    return f"{kind}:{cfg.get(model, '') if model else ''}"


def is_local(rs: dict[str, Any]) -> bool:
    """A model that runs on this PC: Ollama itself, or OpenCode pointed at Ollama / LM Studio."""
    key = model_key(rs)
    return key.startswith("ollama:") or key.startswith(("opencode:ollama/", "opencode:lmstudio/"))


def role_settings(cfg: dict[str, Any], role: str) -> dict[str, Any]:
    """The assistant's settings with this role's provider and model, if it has its own."""
    own = (cfg.get("agent_models") or {}).get(role) or {}
    kind = own.get("provider") or ""
    if not kind:
        return cfg
    out = {**cfg, "provider": kind}
    field = MODEL_FIELDS.get(kind)
    if field and own.get("model"):
        out[field] = own["model"]
    return out


def plan_roles(cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Settings per model role that speaks under the current mode and preset (rules-only roles left out)."""
    if cfg.get("ai_mode", "single") != "multi":
        return {}
    preset = PRESETS.get(cfg.get("agents_preset", "balanced"), PRESETS["balanced"])
    out = {}
    for role in preset.roles:
        rs = role_settings(cfg, role)
        if rs.get("provider", "off") != "off":
            out[role] = {**rs, "max_tokens": min(int(rs.get("max_tokens") or 2048), preset.max_tokens)}
    return out


def build_providers(cfg: dict[str, Any]) -> dict[str, Any]:
    """Providers per speaking role; roles sharing a provider and model share one instance."""
    from statflow_core.guide.providers import make_provider

    cache: dict[str, Any] = {}
    out = {}
    for role, rs in plan_roles(cfg).items():
        key = model_key(rs)
        if key not in cache:
            cache[key] = make_provider({**rs, "ai_mode": "single"})
        if cache[key] is not None:
            out[role] = cache[key]
    return out


def _billions(model: str) -> float | None:
    import re

    m = re.search(r"(\d+(?:\.\d+)?)\s*[bB]\b", model.replace(":", " "))
    return float(m.group(1)) if m else None


def seconds_per_call(
    rs: dict[str, Any], hw: dict[str, Any], stats: dict[str, dict[str, float]]
) -> dict[str, Any]:
    key = model_key(rs)
    if key in stats and stats[key].get("runs", 0) > 0:
        return {"seconds": stats[key]["per_call"], "source": "measured", "runs": int(stats[key]["runs"])}
    kind = rs.get("provider")
    hosted_api = kind in ("anthropic", "openai") and not str(rs.get("openai_url", "")).startswith(
        ("http://127.", "http://localhost")
    )
    if (hosted_api or kind == "opencode") and not is_local(rs):
        return {"seconds": CLOUD_SECONDS, "source": "default"}
    size = _billions(key.split(":", 1)[1]) or 7.0
    per = DEV_SECONDS_PER_BILLION * size
    if (hw.get("vram") or 0) > 0 or hw.get("apple_silicon"):
        per /= GPU_SPEEDUP
    return {"seconds": round(per, 1), "source": "default"}


def estimate(cfg: dict[str, Any], hw: dict[str, Any], prompt_tokens: int, flagged: bool) -> dict[str, Any]:
    """Time, model calls, tokens and cost of one debate under the current settings.

    ``prompt_tokens``: the approximate input of one call for this workflow and question; ``flagged``:
    whether the Econometrician is active (repeated measures, time or causal wording)."""
    roles = plan_roles(cfg)
    if not flagged:
        roles.pop("econometrician", None)
    preset = PRESETS.get(cfg.get("agents_preset", "balanced"), PRESETS["balanced"])
    stats = load_stats()
    rows = []
    low = high = 0.0
    tokens_in = tokens_out = 0
    cost: float | None = 0.0
    for role, rs in roles.items():
        speed = seconds_per_call(rs, hw, stats)
        key = model_key(rs)
        # one call per round, plus at most one retry per call for a rejected message
        calls_min, calls_max = 1, preset.rounds * 2
        low += speed["seconds"] * calls_min
        high += speed["seconds"] * calls_max
        tin, tout = prompt_tokens * preset.rounds, OUTPUT_TOKENS * preset.rounds
        tokens_in += tin
        tokens_out += tout
        price = PRICES.get(key)
        local = is_local(rs)
        if price is not None and cost is not None:
            cost += (tin * price[0] + tout * price[1]) / 1e6
        elif not local:
            cost = None  # unknown price for at least one cloud model
        rows.append({"role": role, "model": key, "local": local, **speed})
    # local agents share one machine and take turns; cloud agents also run one after the other
    return {
        "mode": cfg.get("ai_mode", "single"),
        "preset": preset.id,
        "rounds": preset.rounds,
        "roles": rows,
        "seconds_min": round(low),
        "seconds_max": round(high),
        "model_calls_max": preset.rounds * 2 * len(roles),
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "cost_usd": round(cost, 4) if cost is not None and roles else (0.0 if not roles else None),
        "prices_checked": PRICES_CHECKED,
        "leaves_machine": any(not r["local"] for r in rows),
    }


def auto_setup(
    hw: dict[str, Any], preference: str, *, has_keys: dict[str, bool], recommended: str | None
) -> dict[str, Any]:
    """Suggested mode, preset and models from the hardware and the user's preference.

    ``preference``: ``private`` (nothing leaves the PC), ``balanced`` or ``quality`` (cloud allowed).
    ``recommended``: the largest local model that fits (``hardware.recommendations``)."""
    ram_gb = (hw.get("ram") or 0) / 1024**3
    vram_gb = (hw.get("vram") or 0) / 1024**3
    strong = vram_gb >= 8 or bool(hw.get("apple_silicon") and ram_gb >= 16)
    reasons: list[str] = []
    cloud = next((k for k in ("opencode", "anthropic", "openai") if has_keys.get(k)), None)
    if preference != "private" and cloud:
        reasons.append("cloud_key")
        return {
            "ai_mode": "multi",
            "agents_preset": "rigorous" if preference == "quality" else "balanced",
            "provider": cloud,
            "reasons": reasons,
        }
    if recommended is None:
        reasons.append("no_local_model_fits")
        return {
            "ai_mode": "off" if preference == "private" else "single",
            "agents_preset": "fast",
            "provider": "off" if preference == "private" else "",
            "reasons": reasons,
            "suggest_cloud": preference != "private",
        }
    size = _billions(recommended) or 3.0
    if strong and size >= 7:
        reasons.append("gpu")
        return {
            "ai_mode": "multi",
            "agents_preset": "balanced",
            "provider": "ollama",
            "ollama_model": recommended,
            "reasons": reasons,
        }
    reasons.append("cpu_only" if not strong else "small_model")
    if ram_gb < 12:
        reasons.append("low_ram")
    # on a CPU a debate takes minutes: keep one assistant model by default, multi-agent only as Fast
    return {
        "ai_mode": "single",
        "agents_preset": "fast",
        "provider": "ollama",
        "ollama_model": recommended,
        "reasons": reasons,
        "suggest_cloud": preference != "private",
    }
