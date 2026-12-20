"""Custom nodes (brief §6.2 "Edit as custom node"): a built-in node is copied into the user's own toolbox and
edited there. The built-in node is never changed, so existing workflows keep their results.
"""

from __future__ import annotations

import ast
import re
import shutil
from pathlib import Path

import yaml

from statflow_core.nodes.manifest import ManifestError, NodeManifest, load_manifest
from statflow_core.nodes.registry import NodeRegistry
from statflow_core.nodes.types import NodeError
from statflow_core.paths import custom_toolbox_dir

PREFIX = "custom."


def _free_name(base: str, registry: NodeRegistry, root: Path) -> str:
    stem = re.sub(r"[^a-z0-9_]", "_", base.lower()).strip("_") or "node"
    name, i = stem, 2
    while f"{PREFIX}{name}" in registry or (root / name).exists():
        name, i = f"{stem}_{i}", i + 1
    return name


def make_custom(manifest: NodeManifest, registry: NodeRegistry) -> NodeManifest:
    """Copy ``manifest``'s node into the custom toolbox under a new id and register it."""
    root = custom_toolbox_dir() / "custom" / "nodes"
    root.mkdir(parents=True, exist_ok=True)
    name = _free_name(manifest.id.split(".", 1)[1], registry, root)
    target = root / name
    shutil.copytree(manifest.directory, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    path = target / "node.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["id"] = f"{PREFIX}{name}"
    data["name"] = f"{data['name']} (custom)"
    data["version"] = "1.0.0"
    data["menu"] = "Custom"
    data.pop("equivalence", None)  # an edited copy has no verified equivalence
    data.pop("i18n", None)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    for tr in (target / "i18n").glob("*.yaml"):
        tr_data = yaml.safe_load(tr.read_text(encoding="utf-8")) or {}
        if tr_data.get("name"):
            tr_data["name"] = f"{tr_data['name']} (custom)"
        tr.write_text(yaml.safe_dump(tr_data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    custom = load_manifest(path)
    registry.register(custom)
    return custom


def save_source(manifest: NodeManifest, code: str) -> None:
    """Replace a custom node's implementation after checking that it is valid Python with a run()."""
    if not manifest.id.startswith(PREFIX):
        raise NodeError(
            "Built-in nodes cannot be edited.",
            why="Their code is shared by every workflow and checked by StatFlow's tests.",
            fix="Use 'Edit as custom node' to make your own copy.",
            code="read_only",
        )
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise NodeError(
            f"Python syntax error on line {exc.lineno}: {exc.msg}.",
            why="The code must be valid Python before it is saved.",
            fix="Correct the line shown.",
            code="syntax_error",
        ) from exc
    if not any(isinstance(n, ast.FunctionDef) and n.name == "run" for n in tree.body):
        raise NodeError(
            "The code has no run(inputs, params, ctx) function.",
            why="StatFlow calls run() to execute a node.",
            fix="Keep the run function (you can change what it does).",
            code="no_run",
        )
    impl = manifest.directory / manifest.data["entrypoint"]
    impl.write_text(code, encoding="utf-8")
    manifest._module = None  # the next run imports the new code


def constants(code: str) -> list[dict[str, object]]:
    """Top-level ``name = <number|text|True/False>`` lines: the candidates for node parameters."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    out: list[dict[str, object]] = []
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, bool | int | float | str)
            and not node.targets[0].id.startswith("_")
        ):
            v = node.value.value
            kind = (
                "boolean"
                if isinstance(v, bool)
                else "integer"
                if isinstance(v, int)
                else ("number" if isinstance(v, float) else "string")
            )
            out.append({"name": node.targets[0].id, "value": v, "type": kind, "line": node.lineno})
    return out


IMPL = '''"""Custom node made from the code workspace (ADR 0029). Edit it there, or here with care."""

from __future__ import annotations

import random
from typing import Any

import numpy as np
import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError

CODE = {code!r}
PARAMS = {params!r}


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    seed = int(params["seed"])
    random.seed(seed)
    np.random.seed(seed)
    ns: dict[str, Any] = {{"df": inputs["table"].copy(), "pd": pd, "np": np}}
    for name in PARAMS:
        ns[name] = params[name]
    try:
        exec(compile(CODE, "<custom node>", "exec"), ns)
    except Exception as exc:
        raise NodeError(
            f"The node's code failed: {{type(exc).__name__}}: {{exc}}",
            why="This node runs code written in the code workspace.",
            fix="Open the code in the workspace, run it there with the same data, and save the node again.",
            code="code_failed",
        ) from exc
    out = ns.get("result", ns["df"])
    if not isinstance(out, pd.DataFrame):
        raise NodeError(
            "The node's code did not leave a table.",
            why="A code node passes on the table in `result` (or `df` if there is no `result`).",
            fix="End the code with result = <your DataFrame>.",
            code="no_table",
        )
    return {{"table": out}}
'''


def from_code(
    name: str,
    code: str,
    registry: NodeRegistry,
    *,
    params: list[str] | None = None,
    seed: int = 2027,
    summary: str = "",
) -> NodeManifest:
    """Save workspace code as a custom node: input table ``df``, output ``result`` (or ``df``).

    The chosen top-level constants become parameters (their lines are removed from the code, so the node's
    values are used) and ``seed`` seeds ``random`` and NumPy before each run, so results repeat."""
    try:
        ast.parse(code)
    except SyntaxError as exc:
        raise NodeError(
            f"Python syntax error on line {exc.lineno}: {exc.msg}.",
            why="The code must be valid Python before it becomes a node.",
            fix="Correct the line shown and run it once in the console.",
            code="syntax_error",
        ) from exc
    found = {c["name"]: c for c in constants(code)}
    chosen = [p for p in (params or []) if p in found]
    if "seed" in chosen:
        chosen.remove("seed")
    drop = {int(found[p]["line"]) for p in chosen}  # type: ignore[call-overload]
    body = "\n".join(
        f"# {line}  (now a node parameter)" if i in drop else line
        for i, line in enumerate(code.splitlines(), 1)
    )
    root = custom_toolbox_dir() / "custom" / "nodes"
    root.mkdir(parents=True, exist_ok=True)
    node = _free_name(name or "code", registry, root)
    target = root / node
    target.mkdir()
    parameters: list[dict[str, object]] = [
        {"id": p, "type": found[p]["type"], "label": p, "default": found[p]["value"], "level": "essential"}
        for p in chosen
    ]
    parameters.append(
        {
            "id": "seed",
            "type": "integer",
            "label": "Random seed",
            "default": int(seed),
            "level": "standard",
            "description": "Seeds random and NumPy before each run, so results repeat.",
        }
    )
    data = {
        "id": f"{PREFIX}{node}",
        "name": f"{name or node} (code)",
        "category": "prep",
        "version": "1.0.0",
        "engine": "python",
        "entrypoint": "impl.py",
        "icon": "code",
        "menu": "Custom",
        "inputs": [{"id": "table", "type": "table", "label": "Data"}],
        "outputs": [{"id": "table", "type": "table", "label": "Data"}],
        "parameters": parameters,
        "help": {"summary": summary or "Code from the code workspace, saved as a node."},
    }
    (target / "node.yaml").write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    (target / "impl.py").write_text(IMPL.format(code=body, params=chosen), encoding="utf-8")
    manifest = load_manifest(target / "node.yaml")
    registry.register(manifest)
    return manifest


__all__ = ["ManifestError", "constants", "from_code", "make_custom", "save_source"]
