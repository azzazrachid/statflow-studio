"""DAG executor with content-hash caching.

Re-running an unchanged workflow returns cached outputs; re-opening a project and re-running yields
identical results (and identical hashes) without calling any LLM.
"""

from __future__ import annotations

import hashlib
import time
import traceback
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from statflow_core.data.preview import make_preview
from statflow_core.graph.cache import OutputCache
from statflow_core.graph.hashing import file_fingerprint, node_hash
from statflow_core.graph.model import Workflow
from statflow_core.nodes.manifest import NodeManifest
from statflow_core.nodes.registry import NodeRegistry
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.paths import sample_data_dir, user_data_dir

SAMPLE_SCHEME = "sample://"


class WorkflowError(ValueError):
    """Structural problem with the workflow (cycle, unknown node, bad connection)."""


def resolve_file(value: str, project_dir: Path | None = None) -> Path:
    if value.startswith(SAMPLE_SCHEME):
        return sample_data_dir() / value[len(SAMPLE_SCHEME) :]
    p = Path(value).expanduser()
    if not p.is_absolute() and project_dir is not None:
        p = project_dir / p
    return p


@dataclass
class NodeResult:
    node_id: str
    status: str  # done | cached | error | skipped | pending (waits for ▶ under the manual run policy)
    hash: str | None = None
    duration_ms: float = 0.0
    outputs: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    error: dict[str, str] | None = None
    info: dict[str, Any] = field(default_factory=dict)
    template_values: dict[str, Any] | None = None  # for re-rendering sentences in another language

    def to_dict(self, with_previews: bool = True) -> dict[str, Any]:
        d: dict[str, Any] = {
            "node_id": self.node_id,
            "status": self.status,
            "hash": self.hash,
            "duration_ms": round(self.duration_ms, 2),
            "warnings": self.warnings,
            "error": self.error,
            "info": self.info,
        }
        if with_previews:
            d["outputs"] = {k: make_preview(v) for k, v in self.outputs.items()}
        return d


def topological_order(workflow: Workflow) -> list[str]:
    ids = [n.id for n in workflow.nodes]
    if len(ids) != len(set(ids)):
        raise WorkflowError("Two nodes share the same id.")
    indeg = dict.fromkeys(ids, 0)
    children: dict[str, list[str]] = defaultdict(list)
    for e in workflow.edges:
        if e.source not in indeg or e.target not in indeg:
            raise WorkflowError(f"Connection {e.source} → {e.target} refers to a missing node.")
        children[e.source].append(e.target)
        indeg[e.target] += 1
    queue = deque(i for i in ids if indeg[i] == 0)
    order: list[str] = []
    while queue:
        n = queue.popleft()
        order.append(n)
        for c in children[n]:
            indeg[c] -= 1
            if indeg[c] == 0:
                queue.append(c)
    if len(order) != len(ids):
        raise WorkflowError("The workflow contains a loop. Remove one connection to break it.")
    return order


def ancestors(workflow: Workflow, targets: list[str]) -> set[str]:
    parents: dict[str, list[str]] = defaultdict(list)
    for e in workflow.edges:
        parents[e.target].append(e.source)
    seen: set[str] = set()
    stack = list(targets)
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        stack.extend(parents[n])
    return seen


class Executor:
    def __init__(self, registry: NodeRegistry, cache: OutputCache | None = None) -> None:
        self.registry = registry
        self.cache = cache if cache is not None else OutputCache()

    def validate(self, workflow: Workflow) -> list[str]:
        order = topological_order(workflow)
        for n in workflow.nodes:
            if n.type not in self.registry:
                raise WorkflowError(f"Unknown node type '{n.type}' (node {n.id}).")
        for e in workflow.edges:
            src = self.registry.get(workflow.node(e.source).type)
            dst = self.registry.get(workflow.node(e.target).type)
            out = {p["id"]: p for p in src.outputs}.get(e.source_port)
            inp = {p["id"]: p for p in dst.inputs}.get(e.target_port)
            if out is None:
                raise WorkflowError(f"{src.data['name']} has no output '{e.source_port}'.")
            if inp is None:
                raise WorkflowError(f"{dst.data['name']} has no input '{e.target_port}'.")
            if out["type"] != inp["type"]:
                raise WorkflowError(
                    f"Cannot connect {out['type']} output of {src.data['name']} "
                    f"to {inp['type']} input of {dst.data['name']}."
                )
        seen: set[tuple[str, str]] = set()
        for e in workflow.edges:
            key = (e.target, e.target_port)
            if key in seen:
                raise WorkflowError(f"Input '{e.target_port}' of node {e.target} has two connections.")
            seen.add(key)
        return order

    def run(
        self,
        workflow: Workflow,
        targets: list[str] | None = None,
        project_dir: Path | None = None,
        language: str = "en",
        manual: bool = False,
        force: list[str] | None = None,
    ) -> dict[str, NodeResult]:
        """Run (or reuse) every wanted node; sentences are rendered in ``language`` (cache is neutral)."""
        order = self.validate(workflow)
        from statflow_core.project.migrations import migrate_workflow

        workflow, _ = migrate_workflow(workflow, self.registry)  # old parameters → current (ADR 0023)
        wanted = ancestors(workflow, targets) if targets else set(order)
        incoming: dict[str, dict[str, tuple[str, str]]] = defaultdict(dict)
        for e in workflow.edges:
            incoming[e.target][e.target_port] = (e.source, e.source_port)

        results: dict[str, NodeResult] = {}
        for node_id in order:
            if node_id not in wanted:
                continue
            wnode = workflow.node(node_id)
            manifest = self.registry.get(wnode.type)
            defer = manual and node_id not in set(force or [])
            results[node_id] = self._run_node(
                wnode.id, wnode.params, manifest, incoming[node_id], results, project_dir, defer
            )
        if language != "en":
            from statflow_core.nodes.i18n import localize_result

            for node_id, res in results.items():
                results[node_id] = localize_result(
                    res, self.registry.get(workflow.node(node_id).type), language
                )
        return results

    def _run_node(
        self,
        node_id: str,
        raw_params: dict[str, Any],
        manifest: NodeManifest,
        links: dict[str, tuple[str, str]],
        results: dict[str, NodeResult],
        project_dir: Path | None,
        defer_heavy: bool = False,
    ) -> NodeResult:
        # upstream state
        for port in manifest.inputs:
            link = links.get(port["id"])
            if link is None:
                if port.get("optional"):
                    continue
                return NodeResult(
                    node_id,
                    "error",
                    error=NodeError(
                        f"Input '{port.get('label', port['id'])}' is not connected.",
                        why="This node needs data from another node.",
                        fix="Drag a connection from a node's output to this input.",
                        code="missing_input",
                    ).to_dict(),
                )
            parent = results.get(link[0])
            if parent is not None and parent.status == "pending":
                return NodeResult(node_id, "pending", error=dict(WAITING_UPSTREAM))
            if parent is None or parent.status in {"error", "skipped"}:
                return NodeResult(
                    node_id,
                    "skipped",
                    error={
                        "message": "Waiting for an upstream node that failed.",
                        "why": f"Node {link[0]} did not produce a result.",
                        "fix": "Fix the node marked in red first.",
                        "code": "upstream_failed",
                    },
                )
        try:
            params = manifest.resolve_params(raw_params)
            fingerprints: list[str] = []
            for spec in manifest.parameters:
                if spec["type"] == "file" and params.get(spec["id"]):
                    path = resolve_file(params[spec["id"]], project_dir)
                    params[spec["id"]] = str(path)
                    fingerprints.append(file_fingerprint(path))
            parent_hashes = []
            for port in manifest.inputs:
                link = links.get(port["id"])
                if link is not None:
                    parent_hashes.append(f"{port['id']}={results[link[0]].hash}:{link[1]}")
            # params containing resolved absolute paths are hashed via fingerprints, not path strings,
            # so a project moved to another folder or machine keeps the same hashes
            # look-only parameters (affects_cache: false) stay out of the hash when the node can re-render a
            # cached result: changing a colour or a title never recomputes (ADR 0023)
            render = getattr(manifest.module(), "render", None)
            cosmetic = (
                {s["id"] for s in manifest.parameters if s.get("affects_cache") is False} if render else set()
            )
            hashable = {
                k: v
                for k, v in params.items()
                if k not in cosmetic
                and not any(s["id"] == k and s["type"] == "file" for s in manifest.parameters)
            }
            version = manifest.version
            if manifest.id.startswith("custom."):
                # a user-edited node: its code is part of the cache key, so an edit always recomputes
                impl = manifest.directory / manifest.data["entrypoint"]
                version += "+" + hashlib.sha256(impl.read_bytes()).hexdigest()[:16]
            h = node_hash(manifest.id, version, hashable, fingerprints, parent_hashes)
        except NodeError as exc:
            return NodeResult(node_id, "error", error=exc.to_dict())

        inputs: dict[str, Any] = {}
        for port in manifest.inputs:
            link = links.get(port["id"])
            if link is not None:
                inputs[port["id"]] = results[link[0]].outputs[link[1]]
        ctx = NodeContext(
            node_id=node_id, manifest_dir=manifest.directory, data_dir=user_data_dir(), manifest=manifest.data
        )

        cached = self.cache.get(h)
        if cached is not None:
            outputs = cached["outputs"]
            info = dict(cached["info"])
            if render is not None:
                t0 = time.perf_counter()
                try:
                    outputs = render(inputs, params, ctx, dict(outputs))
                    _check_outputs(manifest, outputs)
                except NodeError as exc:
                    return NodeResult(node_id, "error", hash=h, duration_ms=_ms(t0), error=exc.to_dict())
                info["rendered_ms"] = _ms(t0)  # only the look was redrawn; nothing was recomputed
            return NodeResult(
                node_id,
                "cached",
                hash=h,
                outputs=outputs,
                warnings=list(cached["warnings"]),
                info=info,
                template_values=cached.get("template_values"),
            )

        if defer_heavy and is_heavy(manifest, inputs):
            return NodeResult(node_id, "pending", hash=h, error=dict(WAITING_RUN))

        problem = _column_problem(manifest, params, inputs)
        if problem is not None:
            return NodeResult(node_id, "error", hash=h, error=problem.to_dict())

        t0 = time.perf_counter()
        try:
            outputs = manifest.run_function()(inputs, params, ctx)
            _check_outputs(manifest, outputs)
        except NodeError as exc:
            return NodeResult(node_id, "error", hash=h, duration_ms=_ms(t0), error=exc.to_dict())
        except Exception as exc:  # pragma: no cover - defensive: unexpected bug in a node
            return NodeResult(
                node_id,
                "error",
                hash=h,
                duration_ms=_ms(t0),
                error={
                    "message": f"{manifest.data['name']} stopped unexpectedly.",
                    "why": f"{type(exc).__name__}: {exc}",
                    "fix": "Check the parameters; if it keeps happening, report a bug with the details.",
                    "code": "internal_error",
                    "trace": traceback.format_exc(limit=5),
                },
            )
        self.cache.put(
            h,
            {
                "outputs": outputs,
                "warnings": list(ctx.warnings),
                "info": dict(ctx.extra),
                "template_values": ctx.template_values,
            },
        )
        return NodeResult(
            node_id,
            "done",
            hash=h,
            duration_ms=_ms(t0),
            outputs=outputs,
            warnings=list(ctx.warnings),
            info=dict(ctx.extra),
            template_values=ctx.template_values,
        )


HEAVY_ROWS = 100_000
WAITING_RUN = {
    "message": "Waiting for you to run it (▶).",
    "why": "Runs are manual for heavy nodes: this one has a lot of data or declares a long computation.",
    "fix": "Press ▶ on the node, or Run, when the settings are ready.",
    "code": "waiting_for_run",
}
WAITING_UPSTREAM = {
    "message": "Waiting for an earlier node to be run (▶).",
    "why": "A node before this one waits for a manual run.",
    "fix": "Run the node marked 'waiting' first.",
    "code": "waiting_for_upstream",
}


def is_heavy(manifest: NodeManifest, inputs: dict[str, Any]) -> bool:
    """Declared heavy (manifest ``cost: heavy``) or fed with a large table (run policy, brief §5.3)."""
    if manifest.data.get("cost") == "heavy":
        return True
    return any(isinstance(v, pd.DataFrame) and len(v) > HEAVY_ROWS for v in inputs.values())


def _column_problem(
    manifest: NodeManifest, params: dict[str, Any], inputs: dict[str, Any]
) -> NodeError | None:
    """Check column parameters against the real input tables (the validation engine, ADR 0025)."""
    from statflow_core.nodes.manifest import issue_error
    from statflow_core.nodes.validation import columns_of, validate_params

    ports = {
        str(s["from_input"])
        for s in manifest.parameters
        if s["type"] in ("column", "columns") and s.get("from_input")
    }
    tables = {p: inputs[p] for p in ports if isinstance(inputs.get(p), pd.DataFrame)}
    if not tables:
        return None
    columns = {p: columns_of(df) for p, df in tables.items()}
    issues = [
        i
        for i in validate_params(manifest, params, columns)
        if i.severity == "error" and i.code in ("column_missing", "column_kind")
    ]
    return issue_error(manifest, issues[0]) if issues else None


def _ms(t0: float) -> float:
    return (time.perf_counter() - t0) * 1000.0


_TYPE_CHECKS: dict[str, type | tuple[type, ...]] = {
    "table": pd.DataFrame,
    "chart": dict,
    "text": str,
    "scalar": (int, float, str, bool),
}


def _check_outputs(manifest: NodeManifest, outputs: Any) -> None:
    if not isinstance(outputs, dict):
        raise TypeError(f"{manifest.id}.run() must return a dict of outputs")
    for port in manifest.outputs:
        if port["id"] not in outputs:
            if port.get("optional"):
                continue
            raise TypeError(f"{manifest.id} did not return output '{port['id']}'")
        expected = _TYPE_CHECKS.get(port["type"])
        if expected is not None and not isinstance(outputs[port["id"]], expected):
            raise TypeError(f"{manifest.id} output '{port['id']}' must be {port['type']}")
