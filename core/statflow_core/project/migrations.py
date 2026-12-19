"""Versioned migrations of node parameters (ADR 0023).

A workflow node may record ``version``: the node version its parameters were written for. Nodes saved
before versions were recorded have none and count as "legacy" (every migration applies). Migrations run in
version order; each must be idempotent, so running it on parameters that are already migrated changes
nothing. The executor migrates before hashing, so old projects give the same results as before.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from statflow_core.graph.model import Workflow
    from statflow_core.nodes.registry import NodeRegistry

Migration = Callable[[dict[str, Any]], dict[str, Any]]
MIGRATIONS: dict[str, list[tuple[str, Migration]]] = {}


def version_key(version: str | None) -> tuple[int, ...]:
    if not version:
        return (0,)
    parts = []
    for p in str(version).split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


def migration(node_type: str, to_version: str) -> Callable[[Migration], Migration]:
    """Register ``fn`` as the step that brings ``node_type`` parameters up to ``to_version``."""

    def register(fn: Migration) -> Migration:
        steps = MIGRATIONS.setdefault(node_type, [])
        steps.append((to_version, fn))
        steps.sort(key=lambda s: version_key(s[0]))
        return fn

    return register


def migrate_params(
    node_type: str, params: dict[str, Any], from_version: str | None, to_version: str
) -> dict[str, Any]:
    out = dict(params)
    start, end = version_key(from_version), version_key(to_version)
    for step_version, fn in MIGRATIONS.get(node_type, []):
        v = version_key(step_version)
        if start < v <= end:
            out = fn(dict(out))
    return out


def migrate_workflow(
    workflow: Workflow, registry: NodeRegistry
) -> tuple[Workflow, dict[str, dict[str, Any]]]:
    """A copy of ``workflow`` with every node at its current version, and the nodes whose params changed."""
    changed: dict[str, dict[str, Any]] = {}
    nodes = []
    for node in workflow.nodes:
        try:
            current = registry.get(node.type).version
        except KeyError:
            nodes.append(node)  # unknown node type: the executor reports it
            continue
        params = node.params
        if node.version != current:
            params = migrate_params(node.type, node.params, node.version, current)
            if params != node.params:
                changed[node.id] = {"version": current, "params": params}
        nodes.append(node.model_copy(update={"params": params, "version": current}))
    return workflow.model_copy(update={"nodes": nodes}), changed


def _register_builtin() -> None:
    """Built-in node migrations live in this module's submodules (imported for their side effects)."""
    from statflow_core.project import node_migrations  # noqa: F401


_register_builtin()
