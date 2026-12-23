"""Flow Guide tools (§9). The AI acts only through these typed, validated tools.

Tools work on a *draft* copy of the workflow. Changes are recorded as actions; nothing runs before the
user approves the plan card (unless they turned on auto-approve). The model sees metadata and summaries
only — never raw rows.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

import jsonschema
import pandas as pd

from statflow_core.advisor import knowledge
from statflow_core.advisor.engine import recommend, verify
from statflow_core.advisor.pitfalls import check_workflow
from statflow_core.advisor.plan import Plan, plan_from_question
from statflow_core.advisor.profile import DataProfile, profile
from statflow_core.graph import Executor, Workflow, WorkflowError
from statflow_core.nodes import NodeError
from statflow_core.nodes.registry import NodeRegistry
from statflow_core.stats.report import Report

READ_ONLY = {
    "profile_data",
    "propose_plan",
    "recommend_methods",
    "explain_result",
    "draft_story",
    "get_workflow",
    "get_node",
}
ANALYSIS_CATEGORIES = {"stats", "survey", "explore"}
STEP_X = 300


def _obj(props: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": required or [], "additionalProperties": False}


PLAN_SCHEMA = _obj(
    {
        "goal": {"type": "string", "enum": sorted(knowledge.goals())},
        "outcome": {"type": "string"},
        "group": {"type": "string"},
        "predictors": {"type": "array", "items": {"type": "string"}},
        "variables": {"type": "array", "items": {"type": "string"}},
        "items": {"type": "array", "items": {"type": "string"}},
        "first": {"type": "string"},
        "second": {"type": "string"},
        "time": {"type": "string"},
        "event": {"type": "string"},
        "mu": {"type": ["number", "null"]},
        "design": {"type": "string", "enum": ["independent", "paired", "one_sample", ""]},
        "observational": {"type": "boolean"},
    },
    ["goal"],
)
PLAN_SCHEMA["additionalProperties"] = True  # propose_plan returns extra notes; they are ignored

TOOLS: list[dict[str, Any]] = [
    {
        "name": "profile_data",
        "description": "Describe the dataset: each column's name, label, measurement level, levels and "
        "summary statistics. Metadata only — no rows. Call this first.",
        "input_schema": _obj({}),
    },
    {
        "name": "propose_plan",
        "description": "Turn the user's question into an analysis plan (goal, outcome, grouping, "
        "predictors, design, observational) with StatFlow's rules. Returns a plan you may edit.",
        "input_schema": _obj({"question": {"type": "string"}}, ["question"]),
    },
    {
        "name": "recommend_methods",
        "description": "Ask StatFlow's rules engine which methods fit a plan and the data. Returns the "
        "recommended method (node type and parameters), alternatives, and assumption checks with traffic "
        "lights. You must use this before adding an analysis node.",
        "input_schema": _obj({"plan": PLAN_SCHEMA}, ["plan"]),
    },
    {
        "name": "add_node",
        "description": "Add a node to the workflow (connected to the data automatically when it takes a "
        "table). Use the node type and parameters returned by recommend_methods.",
        "input_schema": _obj(
            {
                "type": {"type": "string", "description": "Node type, e.g. stats.t_test_independent"},
                "params": {"type": "object"},
                "label": {"type": "string"},
                "connect_from": {"type": "string", "description": "Node id to take the table from"},
            },
            ["type"],
        ),
    },
    {
        "name": "connect_nodes",
        "description": "Connect an output of one node to an input of another. Ports are chosen "
        "automatically when omitted.",
        "input_schema": _obj(
            {
                "source": {"type": "string"},
                "target": {"type": "string"},
                "source_port": {"type": "string"},
                "target_port": {"type": "string"},
            },
            ["source", "target"],
        ),
    },
    {
        "name": "set_parameters",
        "description": "Change parameters of a node in the workflow.",
        "input_schema": _obj(
            {"node_id": {"type": "string"}, "params": {"type": "object"}}, ["node_id", "params"]
        ),
    },
    {
        "name": "run_workflow",
        "description": "Run the workflow. Unless the user turned on auto-approve, this waits for the user "
        "to approve the plan card and returns status 'waiting_for_approval'.",
        "input_schema": _obj({}),
    },
    {
        "name": "explain_result",
        "description": "Get the result of an executed analysis node: one-sentence answer, plain "
        "explanation, APA line, key numbers and assumption checks. Quote numbers only from here.",
        "input_schema": _obj(
            {
                "node_id": {"type": "string"},
                "level": {"type": "string", "enum": ["beginner", "standard", "expert"]},
            },
            ["node_id"],
        ),
    },
    {
        "name": "draft_story",
        "description": "Draft a short data story (context, question, key finding, evidence, implication, "
        "action) from executed results; every sentence is linked to its node.",
        "input_schema": _obj({"node_ids": {"type": "array", "items": {"type": "string"}}}),
    },
    {
        "name": "suggest_dashboard",
        "description": "Preview: suggest KPI tiles and charts for the analysed variables.",
        "input_schema": _obj({}),
    },
    {
        "name": "get_workflow",
        "description": "The workflow on the canvas: each node's id, type, label, category, status and "
        "warnings, and the connections. No data.",
        "input_schema": _obj({}),
    },
    {
        "name": "get_node",
        "description": "One node in detail: every setting with its type, options, current value, default, "
        "impact (cosmetic, analytical, data, structural) and aliases, the columns that reach it (names, "
        "kinds) and a summary of its result when it has run. No rows.",
        "input_schema": _obj({"node_id": {"type": "string"}}, ["node_id"]),
    },
    {
        "name": "propose_changes",
        "description": "Propose changes to nodes already on the canvas. Nothing changes until the user "
        "presses Apply on the diff card. Each change is {node_id, param, to} (optionally 'from', the "
        "current value), or a structural operation {op: remove_node, node_id} / {op: connect | disconnect, "
        "source, source_port, target, target_port}. Change only the nodes the user referred to. Returns "
        "the validation result; fix the problems it lists and propose again.",
        "input_schema": _obj(
            {
                "intent": {"type": "string", "description": "The user's request in a few words"},
                "changes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "node_id": {"type": "string"},
                            "param": {"type": "string"},
                            "to": {},
                            "from": {},
                            "op": {"type": "string", "enum": ["set", "remove_node", "connect", "disconnect"]},
                            "source": {"type": "string"},
                            "source_port": {"type": "string"},
                            "target": {"type": "string"},
                            "target_port": {"type": "string"},
                        },
                    },
                    "minItems": 1,
                },
                "explanation": {"type": "string", "description": "One short sentence for the user"},
            },
            ["changes"],
        ),
    },
]
TOOL_NAMES = {t["name"] for t in TOOLS}


class ToolError(ValueError):
    """A tool call the Guide must correct (returned to the model as an error result)."""


@dataclass
class GuideSession:
    """State shared by the tools during one Guide turn."""

    registry: NodeRegistry
    executor: Executor
    workflow: dict[str, Any]
    source_id: str | None = None
    question: str = ""
    auto_approve: bool = False
    language: str = "en"  # language of result sentences returned by executed nodes
    actions: list[dict[str, Any]] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)
    # every tool result the model received (engine-computed); kept for audits, not sent to the UI
    tool_results: list[Any] = field(default_factory=list)
    plan: Plan | None = None
    recommendation: dict[str, Any] | None = None
    results: dict[str, Any] = field(default_factory=dict)
    ran: bool = False
    # nodes the user referred to (None: no limit); a change set outside them is refused (brief §4.4)
    allowed_nodes: set[str] | None = None
    change_set: dict[str, Any] | None = None  # the last valid proposal, shown as a diff card
    workflow_original: dict[str, Any] = field(default_factory=dict, init=False)
    _df: pd.DataFrame | None = None
    _profile: DataProfile | None = None

    # ------------------------------------------------------------------ helpers
    def __post_init__(self) -> None:
        self.workflow_original = copy.deepcopy(self.workflow)
        self.workflow = copy.deepcopy(self.workflow)
        self.workflow.setdefault("nodes", [])
        self.workflow.setdefault("edges", [])
        if not self.source_id:
            self.source_id = self._default_source()

    def node(self, node_id: str) -> dict[str, Any]:
        found = next((n for n in self.workflow["nodes"] if n["id"] == node_id), None)
        if found is None:
            raise ToolError(f"There is no node '{node_id}' in the workflow.")
        return found

    def _category(self, node_type: str) -> str:
        return (
            str(self.registry.get(node_type).data.get("category", "")) if node_type in self.registry else ""
        )

    def _default_source(self) -> str | None:
        """The last data step: a reader or preparation node whose table nothing analyses yet."""
        candidates = [n["id"] for n in self.workflow["nodes"] if self._category(n["type"]) in ("io", "prep")]
        return candidates[-1] if candidates else None

    def table(self) -> pd.DataFrame:
        if self._df is None:
            if not self.source_id:
                raise ToolError(
                    "The workflow has no data yet. Ask the user to open a file or the sample data."
                )
            res = self.executor.run(Workflow.model_validate(self.workflow), [self.source_id]).get(
                self.source_id
            )
            if res is None or res.status not in ("done", "cached"):
                msg = (res.error or {}).get("message", "") if res is not None else ""
                raise ToolError(f"The data step failed: {msg or 'no result'}")
            df = next((v for v in res.outputs.values() if isinstance(v, pd.DataFrame)), None)
            if df is None:
                raise ToolError("The data step does not produce a table.")
            self._df = df
        return self._df

    def data_profile(self) -> DataProfile:
        if self._profile is None:
            self._profile = profile(self.table())
        return self._profile

    def _new_id(self, node_type: str) -> str:
        base = "g_" + node_type.split(".")[-1]
        ids = {n["id"] for n in self.workflow["nodes"]}
        k = 1
        while f"{base}_{k}" in ids:
            k += 1
        return f"{base}_{k}"

    def _position(self, near: str | None) -> dict[str, float]:
        anchor = next((n for n in self.workflow["nodes"] if n["id"] == near), None)
        x = float((anchor or {}).get("position", {}).get("x", 0.0)) + STEP_X
        y0 = float((anchor or {}).get("position", {}).get("y", 0.0))
        taken = {
            round(float(n.get("position", {}).get("y", 0.0)))
            for n in self.workflow["nodes"]
            if abs(float(n.get("position", {}).get("x", 0.0)) - x) < STEP_X / 2
        }
        y = y0
        while round(y) in taken:
            y += 160
        return {"x": x, "y": y}

    def _ports(self, source: str, target: str, sp: str | None, tp: str | None) -> tuple[str, str]:
        s_man = self.registry.get(self.node(source)["type"])
        t_man = self.registry.get(self.node(target)["type"])
        used = {e["target_port"] for e in self.workflow["edges"] if e["target"] == target}
        if tp is None:
            free = [p for p in t_man.inputs if p["id"] not in used]
            if not free:
                raise ToolError(f"All inputs of '{target}' are already connected.")
            tp_spec = free[0]
            tp = tp_spec["id"]
        else:
            found = next((p for p in t_man.inputs if p["id"] == tp), None)
            if found is None:
                raise ToolError(f"'{target}' has no input '{tp}'. Inputs: {sorted(t_man.input_ids())}.")
            tp_spec = found
        if sp is None:
            match = next((p for p in s_man.outputs if p["type"] == tp_spec["type"]), None)
            if match is None:
                raise ToolError(f"'{source}' has no output that fits input '{tp}' of '{target}'.")
            sp = match["id"]
        elif sp not in s_man.output_ids():
            raise ToolError(f"'{source}' has no output '{sp}'. Outputs: {sorted(s_man.output_ids())}.")
        out_type = next(p["type"] for p in s_man.outputs if p["id"] == sp)
        if out_type != tp_spec["type"]:
            raise ToolError(
                f"Output '{sp}' of '{source}' is a {out_type}; "
                f"input '{tp}' of '{target}' needs a {tp_spec['type']}."
            )
        return sp, tp

    def _report(self, node_id: str) -> Report:
        res = self.results.get(node_id)
        if res is None:
            raise ToolError(f"'{node_id}' has not run yet. Run the workflow (after approval) first.")
        if res.status not in ("done", "cached"):
            raise ToolError(f"'{node_id}' failed: {(res.error or {}).get('message', '')}")
        rep = next((v for v in res.outputs.values() if isinstance(v, Report)), None)
        if rep is None:
            raise ToolError(f"'{node_id}' does not produce a result to explain.")
        return rep

    # ------------------------------------------------------------------ dispatch
    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Validate and run one tool call; errors come back as ``{"error": ...}`` for the model to fix."""
        spec = next((t for t in TOOLS if t["name"] == name), None)
        try:
            if spec is None:
                raise ToolError(f"Unknown tool '{name}'. Available: {', '.join(sorted(TOOL_NAMES))}.")
            try:
                jsonschema.validate(args, spec["input_schema"])
            except jsonschema.ValidationError as exc:
                raise ToolError(f"Invalid arguments for {name}: {exc.message}") from exc
            result = getattr(self, f"tool_{name}")(**args)
        except (ToolError, NodeError, KeyError, WorkflowError) as exc:
            result = {"error": str(exc).strip("'\"")}
        self.trace.append({"tool": name, "args": args, "ok": "error" not in result})
        self.tool_results.append(result)
        return result

    # ------------------------------------------------------------------ tools
    def tool_profile_data(self) -> dict[str, Any]:
        prof = self.data_profile().to_dict()
        prof["source_node"] = self.source_id
        return prof

    def tool_propose_plan(self, question: str) -> dict[str, Any]:
        self.question = self.question or question
        self.plan = plan_from_question(question, self.data_profile())
        return {"plan": self.plan.to_dict()}

    def tool_recommend_methods(self, plan: dict[str, Any]) -> dict[str, Any]:
        try:
            self.plan = Plan.from_dict(plan)
        except (TypeError, ValueError) as exc:
            raise ToolError(f"Invalid plan: {exc}") from exc
        rec = recommend(self.plan, self.table(), self.data_profile())
        options = [
            {
                "node": o.node,
                "name": o.name,
                "params": o.params,
                "status": o.status,
                "recommended": o.recommended,
                "reason": o.reason,
                "checks": [{k: c[k] for k in ("label", "status", "detail")} for c in o.checks],
                "chart": o.chart,
            }
            for o in rec.options
        ]
        self.recommendation = {"goal": rec.goal, "options": options, "problems": rec.problems}
        return self.recommendation

    def tool_add_node(
        self,
        type: str,
        params: dict[str, Any] | None = None,
        label: str | None = None,
        connect_from: str | None = None,
    ) -> dict[str, Any]:
        if type not in self.registry:
            raise ToolError(f"Unknown node type '{type}'.")
        manifest = self.registry.get(type)
        params = dict(params or {})
        source = connect_from or (self.source_id if manifest.inputs else None)
        self._validate(manifest, params, source)
        nid = self._new_id(type)
        node: dict[str, Any] = {"id": nid, "type": type, "params": params, "position": self._position(source)}
        if label:
            node["label"] = label
        out: dict[str, Any] = {"node_id": nid}
        reports = any(p["type"] == "report_block" for p in manifest.outputs)
        if (
            self._category(type) in ANALYSIS_CATEGORIES - {"explore"}
            and reports  # data steps (reverse items, scale scores) are not methods to verify
            and self.plan is not None
            and self.source_id
        ):
            check = verify(type, params, self.plan, self.table())
            out["verified"] = check.verified
            if not check.verified:
                out["warning"] = check.reason
                node["unverified"] = True
        self.workflow["nodes"].append(node)
        self.actions.append({"op": "add_node", "node": copy.deepcopy(node)})
        if source and manifest.inputs:
            out["edge"] = self.tool_connect_nodes(source, nid)["edge"]
        return out

    def _validate(self, manifest: Any, params: dict[str, Any], source: str | None) -> None:
        """The shared validation engine (ADR 0025): every problem at once, columns checked against the data
        flowing in from ``source`` when it can be known without running analyses."""
        from statflow_core.graph.propagation import output_columns
        from statflow_core.nodes.validation import columns_from_preview, validate_params

        columns = None
        if source and manifest.inputs:
            try:
                cols = output_columns(self.executor, Workflow.model_validate(self.workflow), source)
            except (KeyError, WorkflowError):
                cols = None
            if cols is not None:
                info = columns_from_preview(cols)
                columns = {p["id"]: info for p in manifest.inputs}
        issues = [i for i in validate_params(manifest, params, columns) if i.severity == "error"]
        if issues:
            raise ToolError(" ".join(i.message for i in issues))

    def tool_connect_nodes(
        self, source: str, target: str, source_port: str | None = None, target_port: str | None = None
    ) -> dict[str, Any]:
        sp, tp = self._ports(source, target, source_port, target_port)
        edge = {
            "id": f"e_{source}_{sp}_{target}_{tp}",
            "source": source,
            "source_port": sp,
            "target": target,
            "target_port": tp,
        }
        self.workflow["edges"].append(edge)
        self.actions.append({"op": "connect", "edge": dict(edge)})
        return {"edge": edge["id"]}

    def tool_set_parameters(self, node_id: str, params: dict[str, Any]) -> dict[str, Any]:
        node = self.node(node_id)
        if any(n["id"] == node_id for n in self.workflow_original.get("nodes", [])):
            raise ToolError(
                f"'{node_id}' is already on the canvas: use propose_changes so the user can review it."
            )
        merged = {**node.get("params", {}), **params}
        source = next((e["source"] for e in self.workflow["edges"] if e["target"] == node_id), None)
        self._validate(self.registry.get(node["type"]), merged, source)
        node["params"] = merged
        self.actions.append({"op": "set_parameters", "node_id": node_id, "params": dict(params)})
        return {"node_id": node_id, "params": merged}

    def tool_get_workflow(self) -> dict[str, Any]:
        statuses = {nid: r.status for nid, r in self.results.items()}
        nodes = []
        for n in self.workflow["nodes"]:
            res = self.results.get(n["id"])
            nodes.append(
                {
                    "id": n["id"],
                    "type": n["type"],
                    "label": n.get("label") or "",
                    "category": self._category(n["type"]),
                    "status": statuses.get(n["id"], "not run"),
                    "warnings": list(getattr(res, "warnings", None) or [])[:5] if res is not None else [],
                }
            )
        edges = [
            {k: e[k] for k in ("source", "source_port", "target", "target_port")}
            for e in self.workflow["edges"]
        ]
        return {"nodes": nodes, "edges": edges}

    def tool_get_node(self, node_id: str) -> dict[str, Any]:
        from statflow_core.graph.propagation import input_columns
        from statflow_core.nodes.validation import effective_impact

        node = self.node(node_id)
        if node["type"] not in self.registry:
            raise ToolError(f"'{node_id}' has an unknown type '{node['type']}'.")
        manifest = self.registry.get(node["type"])
        category = str(manifest.data.get("category", ""))
        params = node.get("params") or {}
        settings = []
        for spec in manifest.parameters:
            entry: dict[str, Any] = {
                "param": spec["id"],
                "label": spec.get("label") or spec["id"],
                "type": spec["type"],
                "current": params.get(spec["id"], spec.get("default")),
                "default": spec.get("default"),
                "impact": effective_impact(spec, category),
            }
            for key in ("options", "min", "max", "unit", "aliases", "visible_if"):
                if spec.get(key) is not None:
                    entry[key] = spec[key]
            settings.append(entry)
        try:
            ports = input_columns(self.executor, Workflow.model_validate(self.workflow), node_id)
            columns = {
                port: [{"name": c["name"], "kind": c["kind"]} for c in cols]
                for port, cols in ports.items()
                if cols is not None
            }
        except Exception:  # an incomplete graph: no column information
            columns = {}
        out: dict[str, Any] = {
            "id": node_id,
            "type": node["type"],
            "label": node.get("label") or manifest.data.get("name"),
            "settings": settings,
            "columns": columns,
        }
        res = self.results.get(node_id)
        rep = next((v for v in (res.outputs.values() if res else []) if isinstance(v, Report)), None)
        if rep is not None:
            out["result"] = {"answer": rep.answer, "values": rep.values}
        return out

    def tool_propose_changes(
        self, changes: list[dict[str, Any]], intent: str = "", explanation: str = ""
    ) -> dict[str, Any]:
        from statflow_core.guide.changeset import ChangeSetValidator

        # models often write the node type ("prep.missing_values") for the id: map it when exactly one
        # referenced node has that type; anything else is left for the validator to refuse
        ids = {n["id"] for n in self.workflow_original.get("nodes", [])}
        for ch in changes if isinstance(changes, list) else []:
            nid = ch.get("node_id") if isinstance(ch, dict) else None
            if isinstance(nid, str) and nid not in ids:
                same = [
                    n["id"]
                    for n in self.workflow_original.get("nodes", [])
                    if n["type"] == nid and (self.allowed_nodes is None or n["id"] in self.allowed_nodes)
                ]
                if len(same) == 1:
                    ch["node_id"] = same[0]
        result = ChangeSetValidator(self.executor).validate(
            self.workflow_original,
            {"intent": intent or self.question, "changes": changes, "explanation": explanation},
            self.allowed_nodes,
        )
        brief = {k: v for k, v in result.items() if k != "workflow"}
        if result["valid"]:
            self.change_set = brief
            return {"status": "proposed", "detail": "The user sees a diff card and decides.", **brief}
        return {"status": "invalid", "issues": result["issues"], "changes": result["changes"]}

    def tool_run_workflow(self) -> dict[str, Any]:
        if not self.auto_approve:
            if not any(a["op"] == "run" for a in self.actions):
                self.actions.append({"op": "run"})
            return {"status": "waiting_for_approval", "detail": "The user will see the plan card and run it."}
        return self.execute()

    def execute(self) -> dict[str, Any]:
        self.results = self.executor.run(Workflow.model_validate(self.workflow), language=self.language)
        self.ran = True
        summary = {nid: r.status for nid, r in self.results.items()}
        errors = {
            nid: (r.error or {}).get("message", "") for nid, r in self.results.items() if r.status == "error"
        }
        return {"status": "done", "nodes": summary, "errors": errors}

    def tool_explain_result(self, node_id: str, level: str = "standard") -> dict[str, Any]:
        rep = self._report(node_id)
        out: dict[str, Any] = {
            "title": rep.title,
            "answer": rep.answer,
            "explanation": rep.explanation,
            "checks": [{"label": c.label, "status": c.status, "detail": c.detail} for c in rep.checks],
            "warnings": rep.warnings,
        }
        if level != "beginner":
            out["apa"] = rep.technical
            out["values"] = {k: v for k, v in list(rep.values.items())[:40]}
        return out

    def tool_draft_story(self, node_ids: list[str] | None = None) -> dict[str, Any]:
        return {"story": draft_story(self, node_ids)}

    def tool_suggest_dashboard(self) -> dict[str, Any]:
        prof = self.data_profile()
        kpis = [{"label": "Rows", "value": prof.n_rows}]
        if self.plan and self.plan.outcome:
            col = prof.column(self.plan.outcome)
            if col is not None and col.mean is not None:
                kpis.append({"label": f"Average {col.label or col.name}", "value": round(col.mean, 2)})
        charts = [o["chart"] for o in (self.recommendation or {}).get("options", []) if o.get("chart")][:2]
        return {"preview": True, "kpis": kpis, "charts": charts}

    def pitfalls(self) -> list[dict[str, Any]]:
        if not self.ran:
            return []
        found = check_workflow(
            self.workflow["nodes"], self.workflow["edges"], self.results, self.question, self.plan
        )
        return [p.to_dict() for p in found]


def draft_story(session: GuideSession, node_ids: list[str] | None = None) -> list[dict[str, Any]]:
    """Story Mode skeleton: every sentence comes from a template or a node's own text, linked to its node."""
    ids = node_ids or [
        nid
        for nid, r in session.results.items()
        if r.status in ("done", "cached") and any(isinstance(v, Report) for v in r.outputs.values())
    ]
    story: list[dict[str, Any]] = []
    prof = session.data_profile()
    story.append(
        {
            "part": "context",
            "text": f"The data has {prof.n_rows} rows and {len(prof.columns)} variables.",
            "node": session.source_id,
        }
    )
    if session.question:
        story.append({"part": "question", "text": session.question, "node": None})
    for nid in ids:
        try:
            rep = session._report(nid)
        except ToolError:
            continue
        if rep.method.startswith(("Descriptive", "Frequenc")):
            continue
        story.append({"part": "key_finding", "text": rep.answer, "node": nid})
        story.append({"part": "evidence", "text": rep.technical, "node": nid})
    if session.plan is not None and session.plan.observational:
        story.append(
            {
                "part": "implication",
                "node": None,
                "text": "The data are observational: the results describe associations, not causes.",
            }
        )
    story.append(
        {
            "part": "action",
            "node": None,
            "text": "Check the assumption lights and warnings before sharing the result.",
        }
    )
    return story
