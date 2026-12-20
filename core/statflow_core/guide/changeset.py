"""Change sets (brief §4.3–4.4, ADR 0025): the only way the assistant and the command parser modify nodes.

A change set is ``{intent, changes, impact, explanation}``; each change is either a parameter change
``{node_id, param, from, to}`` or a structural operation ``{op: remove_node | connect | disconnect, ...}``.
It is validated as a whole by the same validation engine as manual edits, against the workflow as it is
*now*: a ``from`` that no longer matches means the node changed since the proposal. Nothing is applied
here; the interface applies a valid change set as one undoable history step.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

import pandas as pd

from statflow_core.graph import Executor, Workflow
from statflow_core.nodes.validation import (
    coerce,
    columns_from_preview,
    effective_impact,
    is_visible,
    validate_params,
)

IMPACTS = ("cosmetic", "analytical", "data", "structural")
STRUCTURAL_OPS = ("add_node", "remove_node", "connect", "disconnect")


def max_impact(levels: list[str]) -> str:
    return max(levels, key=IMPACTS.index) if levels else "cosmetic"


@dataclass
class ChangeIssue:
    index: int | None  # change index, or None for the change set as a whole
    code: str
    message: str
    severity: str = "error"

    def to_dict(self) -> dict[str, Any]:
        return {"index": self.index, "code": self.code, "message": self.message, "severity": self.severity}


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, int | float) and isinstance(b, int | float) and not isinstance(a, bool | type(None)):
        return abs(float(a) - float(b)) < 1e-12
    if isinstance(a, str) and isinstance(b, str):
        return a.lower() == b.lower()
    return bool(a == b)


def _friendly(spec: dict[str, Any], manifest: Any, value: Any) -> Any:
    """Values as people (and models) write them: colour names, option labels ("Sturges rule")."""
    if not isinstance(value, str):
        return value
    from statflow_core.guide.commands import COLOURS, _colour, _option, _specs
    from statflow_core.guide.references import norm

    if spec["type"] == "color":
        squashed = {k.replace(" ", ""): k for k in COLOURS}  # "darkblue" as models write it
        return _colour(value) or _colour(squashed.get(value.lower().replace(" ", ""), "")) or value
    if spec["type"] == "enum" and value not in [str(o) for o in spec.get("options") or []]:
        full = next((p for p in _specs(manifest) if p["id"] == spec["id"]), spec)
        return _option(full, norm(value)) or value
    return value


def descendants(workflow: dict[str, Any], roots: set[str]) -> list[str]:
    """Nodes downstream of ``roots`` (not including them), in workflow order."""
    seen: set[str] = set()
    frontier = set(roots)
    while frontier:
        nxt = {e["target"] for e in workflow.get("edges", []) if e["source"] in frontier} - seen - roots
        seen |= nxt
        frontier = nxt
    return [n["id"] for n in workflow.get("nodes", []) if n["id"] in seen]


class ChangeSetValidator:
    def __init__(self, executor: Executor) -> None:
        self.executor = executor
        self.registry = executor.registry

    # ------------------------------------------------------------------ helpers
    def _columns(self, wf: dict[str, Any], node_id: str) -> dict[str, Any]:
        from statflow_core.graph.propagation import input_columns

        try:
            ports = input_columns(self.executor, Workflow.model_validate(wf), node_id)
        except Exception:  # an incomplete graph: validate without column information
            return {}
        return {port: columns_from_preview(cols) for port, cols in ports.items() if cols is not None}

    def _issues(self, wf: dict[str, Any], node: dict[str, Any]) -> set[tuple[str, str, str]]:
        manifest = self.registry.get(node["type"])
        found = validate_params(manifest, node.get("params", {}), self._columns(wf, node["id"]))
        return {(i.param, i.code, i.message) for i in found if i.severity == "error"}

    def _table_shape(self, wf: dict[str, Any], node_id: str) -> tuple[int, int] | None:
        try:
            res = self.executor.run(Workflow.model_validate(wf), [node_id]).get(node_id)
        except Exception:
            return None
        if res is None or res.status not in ("done", "cached"):
            return None
        df = next((v for v in res.outputs.values() if isinstance(v, pd.DataFrame)), None)
        return (len(df), len(df.columns)) if df is not None else None

    # ------------------------------------------------------------------ main
    def validate(
        self,
        workflow: dict[str, Any],
        change_set: dict[str, Any],
        allowed_nodes: set[str] | None = None,
        impact_summary: bool = True,
    ) -> dict[str, Any]:
        before = copy.deepcopy(workflow)
        after = copy.deepcopy(workflow)
        nodes = {n["id"]: n for n in after.get("nodes", [])}
        issues: list[ChangeIssue] = []
        out_changes: list[dict[str, Any]] = []
        impacts: list[str] = []
        touched: set[str] = set()
        added: set[str] = set()

        raw = change_set.get("changes") or []
        if not raw:
            issues.append(ChangeIssue(None, "empty", "The change set has no changes."))
        for i, ch in enumerate(raw):
            op = ch.get("op", "set")
            entry = {**ch, "op": op}
            node_id = str(ch.get("node_id") or ch.get("target") or "")
            if op in STRUCTURAL_OPS:
                impacts.append("structural")
                entry["impact"] = "structural"
                problem = self._structural(after, nodes, entry, op)
                if problem:
                    issues.append(ChangeIssue(i, "structural", problem))
                if op == "add_node" and not problem:
                    added.add(str(entry["node"]["id"]))
                    touched.add(str(entry["node"]["id"]))
                if allowed_nodes is not None and op != "add_node":
                    # a new node may read from any node; everything else must have been referred to
                    keys = (
                        ("target",)
                        if op == "connect" and str(ch.get("target")) in added
                        else ("node_id", "source", "target")
                    )
                    for nid in {str(ch.get(k)) for k in keys if ch.get(k)}:
                        if nid not in allowed_nodes and nid not in added:
                            issues.append(ChangeIssue(i, "not_referenced", f"'{nid}' was not mentioned."))
                touched |= {str(ch.get(k)) for k in ("node_id", "target") if ch.get(k)}
                out_changes.append(entry)
                continue
            if op != "set":
                issues.append(ChangeIssue(i, "unknown_op", f"Unknown operation '{op}'."))
                out_changes.append(entry)
                continue
            node = nodes.get(node_id)
            if node is None:
                issues.append(ChangeIssue(i, "unknown_node", f"There is no node '{node_id}'."))
                out_changes.append(entry)
                continue
            if allowed_nodes is not None and node_id not in allowed_nodes:
                issues.append(
                    ChangeIssue(
                        i,
                        "not_referenced",
                        f"'{node_id}' was not mentioned; ask before changing other nodes.",
                    )
                )
            manifest = self.registry.get(node["type"])
            spec = next((p for p in manifest.parameters if p["id"] == ch.get("param")), None)
            if spec is None:
                issues.append(
                    ChangeIssue(i, "unknown_param", f"'{manifest.id}' has no setting '{ch.get('param')}'.")
                )
                out_changes.append(entry)
                continue
            current = node.get("params", {}).get(spec["id"], spec.get("default"))
            entry["label"] = spec.get("label") or spec["id"]
            entry["current"] = current
            if (
                "from" in ch
                and ch["from"] is not None
                and current is not None
                and not _same(ch["from"], current)
            ):
                issues.append(
                    ChangeIssue(
                        i,
                        "stale",
                        f"{entry['label']} is now {current!r}, not {ch['from']!r}: the node changed.",
                    )
                )
            try:
                value = coerce(spec, _friendly(spec, manifest, ch.get("to")))
            except (TypeError, ValueError):
                issues.append(
                    ChangeIssue(i, "type", f"{entry['label']}: {ch.get('to')!r} is not a valid value.")
                )
                out_changes.append(entry)
                continue
            entry["from"] = current
            entry["to"] = value
            level = effective_impact(spec, str(manifest.data.get("category", "")))
            entry["impact"] = level
            impacts.append(level)
            node.setdefault("params", {})[spec["id"]] = value
            touched.add(node_id)
            out_changes.append(entry)

        # a setting shown only in another mode ("bins" needs a fixed number of bins): switch the mode too,
        # marked as implied, whoever proposed the change
        for nid in sorted(touched & set(nodes)):
            node = nodes[nid]
            manifest = self.registry.get(node["type"])
            specs = {p["id"]: p for p in manifest.parameters}
            state = {k: v.get("default") for k, v in specs.items()} | dict(node.get("params") or {})
            for c in [c for c in list(out_changes) if c.get("node_id") == nid and c.get("op") == "set"]:
                spec = specs.get(str(c.get("param")))
                if spec is None or is_visible(spec, state):
                    continue
                for key, want in (spec.get("visible_if") or {}).items():
                    wanted = want if isinstance(want, list) else [want]
                    if str(state.get(key)) in [str(w) for w in wanted] or key not in specs:
                        continue
                    if any(x.get("node_id") == nid and x.get("param") == key for x in out_changes):
                        continue
                    level = effective_impact(specs[key], str(manifest.data.get("category", "")))
                    out_changes.append(
                        {
                            "op": "set",
                            "node_id": nid,
                            "param": key,
                            "label": specs[key].get("label") or key,
                            "from": state.get(key),
                            "current": state.get(key),
                            "to": wanted[0],
                            "impact": level,
                            "implied": True,
                        }
                    )  # appended: issue indices of the proposed changes stay valid
                    impacts.append(level)
                    node["params"][key] = state[key] = wanted[0]
        # problems the change set introduces (problems that were already there are not its fault)
        for nid in sorted(touched & set(nodes)):
            old = next((n for n in before["nodes"] if n["id"] == nid), None)
            new_problems = self._issues(after, nodes[nid]) - (self._issues(before, old) if old else set())
            for param, _code, message in sorted(new_problems):
                idx = next(
                    (
                        k
                        for k, c in enumerate(out_changes)
                        if c.get("node_id") == nid and c.get("param") == param
                    ),
                    None,
                )
                issues.append(ChangeIssue(idx, "invalid", message))
        for k, c in enumerate(out_changes):
            c["ok"] = not any(x.index == k and x.severity == "error" for x in issues)

        impact = max_impact(impacts)
        downstream = descendants(after, touched)
        summary: dict[str, Any] = {}
        valid = not any(x.severity == "error" for x in issues)
        if valid and impact_summary and impact == "data":
            for nid in sorted({c["node_id"] for c in out_changes if c.get("impact") == "data"}):
                old_shape = self._table_shape(before, nid)
                new_shape = self._table_shape(after, nid)
                if old_shape and new_shape:
                    summary[nid] = {
                        "rows_before": old_shape[0],
                        "rows_after": new_shape[0],
                        "cols_before": old_shape[1],
                        "cols_after": new_shape[1],
                    }
        return {
            "valid": valid,
            "intent": change_set.get("intent", ""),
            "explanation": change_set.get("explanation", ""),
            "impact": impact,
            "declared_impact": change_set.get("impact"),
            "changes": out_changes,
            "issues": [x.to_dict() for x in issues],
            "downstream": downstream,
            "summary": summary,
            "workflow": after,
        }

    def _structural(
        self, wf: dict[str, Any], nodes: dict[str, dict[str, Any]], ch: dict[str, Any], op: str
    ) -> str | None:
        if op == "add_node":
            raw_spec = ch.get("node")
            spec: dict[str, Any] = raw_spec if isinstance(raw_spec, dict) else {}
            ntype = str(spec.get("type") or "")
            if ntype not in self.registry:
                return f"There is no node type '{ntype}'."
            nid = str(spec.get("id") or "")
            if not nid or nid in nodes:
                stem = ntype.split(".")[-1]
                nid = next(f"{stem}_{i}" for i in range(1, 1000) if f"{stem}_{i}" not in nodes)
            node = {
                "id": nid,
                "type": ntype,
                "version": self.registry.get(ntype).data.get("version"),
                "params": dict(spec.get("params") or {}),
                "position": spec.get("position") or {"x": 0, "y": 0},
            }
            if spec.get("label"):
                node["label"] = str(spec["label"])[:80]
            ch["node"] = node
            ch["label"] = self.registry.get(ntype).data.get("name", ntype)
            wf["nodes"].append(node)
            nodes[nid] = node
            inputs = [i for i in spec.get("inputs") or [] if isinstance(i, dict)]
            for k, inp in enumerate(inputs):
                if str(inp.get("source")) not in nodes:
                    return f"There is no node '{inp.get('source')}' to read from."
                wf["edges"].append(
                    {
                        "id": f"e_{inp['source']}_{nid}_{k}",
                        "source": str(inp["source"]),
                        "source_port": str(inp.get("source_port") or "table"),
                        "target": nid,
                        "target_port": str(inp.get("target_port") or "table"),
                    }
                )
            node["inputs"] = inputs
            try:
                self.executor.validate(Workflow.model_validate(wf))
            except Exception as exc:
                return f"This node cannot be connected that way: {str(exc).strip(chr(39))}"
            return None
        if op == "remove_node":
            nid = str(ch.get("node_id"))
            if nid not in nodes:
                return f"There is no node '{nid}'."
            wf["nodes"] = [n for n in wf["nodes"] if n["id"] != nid]
            wf["edges"] = [e for e in wf["edges"] if nid not in (e["source"], e["target"])]
            nodes.pop(nid)
            return None
        keys = ("source", "source_port", "target", "target_port")
        if any(not ch.get(k) for k in keys):
            return f"{op} needs source, source_port, target and target_port."
        edge = {k: str(ch[k]) for k in keys}
        exists = [e for e in wf["edges"] if all(e[k] == edge[k] for k in keys)]
        if op == "disconnect":
            if not exists:
                return "These nodes are not connected that way."
            wf["edges"] = [e for e in wf["edges"] if e not in exists]
            return None
        if edge["source"] not in nodes or edge["target"] not in nodes:
            return "Both nodes must exist."
        if exists:
            return "These nodes are already connected."
        wf["edges"].append({"id": f"e_{edge['source']}_{edge['target']}_{edge['target_port']}", **edge})
        try:
            self.executor.validate(Workflow.model_validate(wf))
        except Exception as exc:
            return f"This connection is not possible: {str(exc).strip(chr(39))}"
        return None
