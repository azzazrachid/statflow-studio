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


__all__ = ["ManifestError", "make_custom", "save_source"]
