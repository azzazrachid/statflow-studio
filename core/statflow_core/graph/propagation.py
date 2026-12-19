"""Column propagation (ADR 0025): the columns flowing into a node, before the analysis itself runs.

Used by column dropdowns before the first run and by the validation endpoint. Nodes whose manifest declares
a ``columns`` rule (``passthrough``, ``selects``/``drops``) get their output columns from their input without
computing anything. Other table producers (readers, most preparation steps) are run through the executor,
which uses its cache, so repeated calls are instant. Analyses downstream of the node are never run.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd

from statflow_core.data.preview import table_columns
from statflow_core.graph.model import Workflow

if TYPE_CHECKING:
    from statflow_core.graph.executor import Executor

ColumnList = list[dict[str, Any]]


class _Propagator:
    def __init__(self, executor: Executor, workflow: Workflow, project_dir: Any = None) -> None:
        from statflow_core.project.migrations import migrate_workflow

        self.ex = executor
        self.wf, _ = migrate_workflow(workflow, executor.registry)
        self.project_dir = project_dir
        self.memo: dict[tuple[str, str], ColumnList | None] = {}
        self.incoming: dict[str, dict[str, tuple[str, str]]] = {}
        for e in self.wf.edges:
            self.incoming.setdefault(e.target, {})[e.target_port] = (e.source, e.source_port)

    def output(self, node_id: str, port: str) -> ColumnList | None:
        key = (node_id, port)
        if key not in self.memo:
            self.memo[key] = self._output(node_id, port)
        return self.memo[key]

    def _output(self, node_id: str, port: str) -> ColumnList | None:
        node = self.wf.node(node_id)
        manifest = self.ex.registry.get(node.type)
        rule = manifest.data.get("columns") or {}
        first_in = manifest.inputs[0]["id"] if manifest.inputs else None
        first_out = manifest.outputs[0]["id"] if manifest.outputs else None
        if port == first_out and first_in and rule.get("rule") == "passthrough":
            return self.input(node_id, first_in)
        if port == first_out and first_in and (rule.get("selects") or rule.get("drops")):
            cols = self.input(node_id, first_in)
            params = node.params
            if cols is not None and not params.get("rename"):
                keep = list(params.get(rule.get("selects", ""), []) or [])
                drop = set(params.get(rule.get("drops", ""), []) or [])
                by_name = {c["name"]: c for c in cols}
                chosen = [by_name[k] for k in keep if k in by_name] if keep else cols
                return [c for c in chosen if c["name"] not in drop]
        return self._executed(node_id, port)

    def _executed(self, node_id: str, port: str) -> ColumnList | None:
        """Run the node (and what it needs) through the cache; None when it cannot run yet."""
        try:
            res = self.ex.run(self.wf, [node_id], project_dir=self.project_dir).get(node_id)
        except (KeyError, ValueError):
            return None
        value = res.outputs.get(port) if res and res.status in ("done", "cached") else None
        return table_columns(value) if isinstance(value, pd.DataFrame) else None

    def input(self, node_id: str, port: str) -> ColumnList | None:
        link = self.incoming.get(node_id, {}).get(port)
        return self.output(*link) if link else None


def input_columns(
    executor: Executor, workflow: Workflow, node_id: str, project_dir: Any = None
) -> dict[str, ColumnList | None]:
    """Columns arriving at each input port of ``node_id`` (None: unknown until the upstream node works)."""
    prop = _Propagator(executor, workflow, project_dir)
    manifest = executor.registry.get(prop.wf.node(node_id).type)
    return {p["id"]: prop.input(node_id, p["id"]) for p in manifest.inputs}


def output_columns(
    executor: Executor, workflow: Workflow, node_id: str, port: str | None = None, project_dir: Any = None
) -> ColumnList | None:
    """Columns of a node's table output (its first table output when ``port`` is None)."""
    prop = _Propagator(executor, workflow, project_dir)
    manifest = executor.registry.get(prop.wf.node(node_id).type)
    if port is None:
        port = next((p["id"] for p in manifest.outputs if p["type"] == "table"), None)
        if port is None:
            return None
    return prop.output(node_id, port)
