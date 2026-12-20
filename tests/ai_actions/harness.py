"""Run and score the AI action evaluation (brief §11): one assistant turn per instruction, scored against the
expected change set. Used by the unit test (AI off: parser and rules) and by scripts/ai_actions/run.py
(real local or online models).
"""

from __future__ import annotations

import colorsys
import json
import time
from pathlib import Path
from typing import Any

import yaml

from statflow_core.graph import Executor
from statflow_core.graph.cache import OutputCache
from statflow_core.guide.agent import run_turn
from statflow_core.guide.tools import GuideSession
from statflow_core.nodes.registry import NodeRegistry

HERE = Path(__file__).parent
GATES = {"node": 0.95, "params": 0.90, "unauthorized": 0, "ask": 0.90}

# colour families by hue (degrees) for "~blue"-style expectations
FAMILIES = {
    "red": [(330, 360), (0, 30)],
    "orange": [(20, 50)],
    "yellow": [(45, 70)],
    "green": [(80, 185)],
    "blue": [(185, 260)],
    "purple": [(260, 330)],
}


def load_cases() -> list[dict[str, Any]]:
    return list(yaml.safe_load((HERE / "cases.yaml").read_text(encoding="utf-8")))


def load_workflow() -> dict[str, Any]:
    return dict(json.loads((HERE / "workflow.json").read_text(encoding="utf-8")))


def _colour_family(value: Any, family: str) -> bool:
    text = str(value).strip().lower()
    if not (text.startswith("#") and len(text) in (4, 7)):
        return False
    if len(text) == 4:
        text = "#" + "".join(c * 2 for c in text[1:])
    r, g, b = (int(text[i : i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if s < 0.25 or v < 0.15:
        return False
    deg = h * 360
    return any(lo <= deg <= hi for lo, hi in FAMILIES[family])


def matches(want: Any, have: Any) -> bool:
    if isinstance(want, str) and want.startswith("~"):
        return _colour_family(have, want[1:])
    if isinstance(want, bool) or isinstance(have, bool):
        return want is have or (isinstance(have, str) and str(want).lower() == have.lower())
    if isinstance(want, int | float) and isinstance(have, int | float):
        return abs(float(want) - float(have)) < 1e-6
    if isinstance(want, str) and have is not None:
        return want.strip().casefold() == str(have).strip().casefold()
    return bool(want == have)


def score(case: dict[str, Any], outcome: dict[str, Any]) -> dict[str, Any]:
    expect = case["expect"]
    cs = outcome.get("change_set") or None
    sets: dict[str, dict[str, Any]] = {}
    removed: set[str] = set()
    for c in (cs or {}).get("changes", []):
        if c.get("op", "set") == "remove_node":
            removed.add(c["node_id"])
        elif c.get("op", "set") == "set":
            sets.setdefault(c["node_id"], {})[c["param"]] = c.get("to")
        else:
            removed.add(str(c.get("target") or c.get("node_id")))
    wanted = dict(expect.get("changes") or {})
    wanted_nodes = set(wanted) | set(expect.get("remove") or [])
    touched = set(sets) | removed
    unauthorized = sorted(touched - wanted_nodes)
    out: dict[str, Any] = {
        "id": case["id"],
        "category": case["category"],
        "proposed": {n: sets.get(n) for n in sorted(sets)} | {n: "removed" for n in sorted(removed)},
        "unauthorized": unauthorized,
        "message": outcome.get("message", ""),
        "clarify": bool(outcome.get("clarify")),
        "error": (outcome.get("error") or {}).get("code"),
    }
    if expect.get("ask"):
        asked = cs is None and (out["clarify"] or "?" in str(outcome.get("message", "")))
        out.update(kind="ask", passed=asked, asked=asked)
        return out
    if expect.get("none") or expect.get("warn"):
        ok = cs is None
        if expect.get("warn"):  # an unsound request: warned (this code) and nothing changed
            ok = ok and outcome.get("warning") == expect["warn"]
        if expect.get("checks"):  # "is it appropriate?": computed checks shown, nothing changed
            ok = ok and bool((outcome.get("checks") or {}).get("items"))
        out.update(kind="none", passed=ok, warning=outcome.get("warning"))
        return out
    node_ok = touched == wanted_nodes
    params_ok = node_ok and set(expect.get("remove") or []) == removed
    allow = expect.get("allow") or {}
    for node, params in wanted.items():
        got = sets.get(node) or {}
        for param, value in params.items():
            if param not in got or not matches(value, got[param]):
                params_ok = False
        extra = set(got) - set(params) - set(allow.get(node) or [])
        if extra:
            params_ok = False
    out.update(kind="action", answered=cs is not None, node_ok=node_ok, params_ok=params_ok, passed=params_ok)
    return out


def summarize(scores: list[dict[str, Any]]) -> dict[str, Any]:
    actions = [s for s in scores if s["kind"] == "action"]
    answered = [s for s in actions if s["answered"]]
    asks = [s for s in scores if s["kind"] == "ask"]
    nones = [s for s in scores if s["kind"] == "none"]

    def rate(items: list[dict[str, Any]], key: str) -> float | None:
        return round(sum(bool(s[key]) for s in items) / len(items), 3) if items else None

    return {
        "cases": len(scores),
        "actions": len(actions),
        "answered": len(answered),
        "node": rate(actions, "node_ok"),
        "params": rate(actions, "params_ok"),
        "node_answered": rate(answered, "node_ok"),
        "params_answered": rate(answered, "params_ok"),
        "unauthorized": sum(len(s["unauthorized"]) for s in scores),
        "ask": rate(asks, "asked"),
        "none_respected": rate(nones, "passed"),
        "passed": sum(bool(s["passed"]) for s in scores),
    }


def run_case(
    case: dict[str, Any],
    registry: NodeRegistry,
    executor: Executor,
    provider: Any = None,
    mode: str = "tools",
    use_parser: bool = True,
) -> dict[str, Any]:
    session = GuideSession(registry, executor, load_workflow(), language=case.get("language", "en"))
    start = time.perf_counter()
    outcome = run_turn(
        session,
        case["instruction"],
        provider,
        case.get("language", "en"),
        mode=mode,
        use_parser=use_parser,
    ).to_dict()
    result = score(case, outcome)
    result["latency_s"] = round(time.perf_counter() - start, 2)
    result["mode"] = outcome.get("mode")
    return result


def new_executor(registry: NodeRegistry) -> Executor:
    return Executor(registry, OutputCache())
