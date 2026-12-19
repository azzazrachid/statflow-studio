"""StatFlow Academy: five-minute missions checked on the user's own workflow (ADR 0019).

A step is done only when the workflow shows it — a node of the right kind that ran with the right
variables, steps connected in order, or a result value — never by clicking "done". Steps of kind
``event`` (e.g. exporting code) are recorded by the UI.
"""

from __future__ import annotations

import operator
from functools import lru_cache
from typing import Any

import yaml

from statflow_core.paths import knowledge_dir

CONCEPTS = (
    "descriptives",
    "visualization",
    "comparison",
    "association",
    "regression",
    "reliability",
    "reproducibility",
)
OPS = {">=": operator.ge, ">": operator.gt, "<=": operator.le, "<": operator.lt, "==": operator.eq}


@lru_cache(maxsize=1)
def missions() -> list[dict[str, Any]]:
    data = yaml.safe_load((knowledge_dir() / "academy" / "missions.yaml").read_text(encoding="utf-8"))
    return list(data["missions"])


def mission(mission_id: str) -> dict[str, Any]:
    for m in missions():
        if m["id"] == mission_id:
            return m
    raise KeyError(mission_id)


def _types(check: dict[str, Any], key: str = "type") -> list[str]:
    v = check[key]
    return [v] if isinstance(v, str) else list(v)


def _params_match(params: dict[str, Any], want: dict[str, Any]) -> bool:
    for k, v in want.items():
        have = params.get(k)
        if v == "*":
            if have in (None, "", [], {}):
                return False
        elif isinstance(v, list):
            if not isinstance(have, list) or not set(v) <= set(have):
                return False
        elif have != v:
            return False
    return True


def _ok(results: dict[str, Any], node_id: str) -> bool:
    r = results.get(node_id)
    return r is not None and r.status in ("done", "cached")


def _upstream(workflow: dict[str, Any], node_id: str) -> set[str]:
    parents: dict[str, set[str]] = {}
    for e in workflow.get("edges", []):
        parents.setdefault(e["target"], set()).add(e["source"])
    seen: set[str] = set()
    stack = [node_id]
    while stack:
        for p in parents.get(stack.pop(), ()):
            if p not in seen:
                seen.add(p)
                stack.append(p)
    return seen


def _values(result: Any) -> dict[str, Any]:
    for out in getattr(result, "outputs", {}).values():
        values = getattr(out, "values", None)
        if isinstance(values, dict):
            return values
    return {}


def check_step(check: dict[str, Any], workflow: dict[str, Any], results: dict[str, Any]) -> bool | None:
    """True/False for workflow checks; None for UI events (recorded by the app)."""
    nodes = workflow.get("nodes", [])
    kind = check["kind"]
    if kind == "event":
        return None
    if kind == "node":
        return any(
            n["type"] in _types(check)
            and _params_match(n.get("params", {}), check.get("params", {}))
            and _ok(results, n["id"])
            for n in nodes
        )
    if kind == "after":
        by_id = {n["id"]: n for n in nodes}
        firsts = _types(check, "first")
        return any(
            n["type"] in _types(check, "then")
            and _ok(results, n["id"])
            and any(by_id[u]["type"] in firsts and _ok(results, u) for u in _upstream(workflow, n["id"]))
            for n in nodes
        )
    if kind == "value":
        op = OPS[check.get("op", ">=")]
        for n in nodes:
            if n["type"] in _types(check) and _ok(results, n["id"]):
                v = _values(results[n["id"]]).get(check["key"])
                if isinstance(v, int | float) and op(v, check["value"]):
                    return True
        return False
    raise ValueError(f"Unknown check kind '{kind}'")


def evaluate(m: dict[str, Any], workflow: dict[str, Any], results: dict[str, Any]) -> list[bool | None]:
    return [check_step(step["check"], workflow, results) for step in m["steps"]]


def localise(m: dict[str, Any], lang: str) -> dict[str, Any]:
    def pick(v: Any) -> Any:
        if isinstance(v, dict) and "en" in v:
            return v.get(lang) or v["en"]
        return v

    return {
        "id": m["id"],
        "concept": m["concept"],
        "minutes": m.get("minutes", 5),
        "dataset": m.get("dataset", ""),
        "illustration": m.get("illustration", m["concept"]),
        "title": pick(m["title"]),
        "story": pick(m["story"]),
        "takeaway": pick(m["takeaway"]),
        "steps": [
            {"text": pick(s["text"]), "kind": s["check"]["kind"], "event": s["check"].get("name")}
            for s in m["steps"]
        ],
    }
