"""Load and validate `node.yaml` manifests, resolve parameters, and import implementations."""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any

import jsonschema
import yaml

from statflow_core.nodes.types import NodeError

SCHEMA_PATH = Path(__file__).with_name("schema") / "node.schema.json"

RunFn = Callable[[dict[str, Any], dict[str, Any], Any], dict[str, Any]]


class ManifestError(ValueError):
    """Raised when a manifest does not satisfy the node contract."""


@cache
def node_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


@dataclass
class NodeManifest:
    data: dict[str, Any]
    path: Path
    _module: ModuleType | None = field(default=None, repr=False)

    @property
    def id(self) -> str:
        return str(self.data["id"])

    @property
    def version(self) -> str:
        return str(self.data["version"])

    @property
    def directory(self) -> Path:
        return self.path.parent

    @property
    def inputs(self) -> list[dict[str, Any]]:
        return list(self.data.get("inputs", []))

    @property
    def outputs(self) -> list[dict[str, Any]]:
        return list(self.data.get("outputs", []))

    @property
    def parameters(self) -> list[dict[str, Any]]:
        return list(self.data.get("parameters", []))

    def input_ids(self) -> set[str]:
        return {p["id"] for p in self.inputs}

    def output_ids(self) -> set[str]:
        return {p["id"] for p in self.outputs}

    def run_function(self) -> RunFn:
        if self._module is None:
            impl = self.directory / self.data["entrypoint"]
            mod_name = "statflow_node_" + self.id.replace(".", "__")
            spec = importlib.util.spec_from_file_location(mod_name, impl)
            if spec is None or spec.loader is None:
                raise ManifestError(f"Cannot import implementation {impl}")
            module = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = module  # needed by dataclasses, pickling and typing in node code
            try:
                spec.loader.exec_module(module)
            except BaseException:
                sys.modules.pop(mod_name, None)
                raise
            if not callable(getattr(module, "run", None)):
                raise ManifestError(f"{impl} does not define run(inputs, params, ctx)")
            self._module = module
        fn: RunFn = self._module.run
        return fn

    def module(self) -> Any:
        """The loaded implementation module (for helpers such as the code exporter's hooks)."""
        self.run_function()
        return self._module

    def resolve_params(self, params: dict[str, Any] | None) -> dict[str, Any]:
        """Fill defaults, coerce simple types and validate. Unknown parameters are rejected."""
        params = dict(params or {})
        known = {p["id"]: p for p in self.parameters}
        unknown = set(params) - set(known)
        if unknown:
            raise NodeError(
                f"Unknown parameter(s): {', '.join(sorted(unknown))}",
                why=f"Node {self.id} v{self.version} does not define them.",
                fix="Remove them, or update the node.",
                code="unknown_parameter",
            )
        resolved: dict[str, Any] = {}
        for pid, spec in known.items():
            value = params.get(pid, spec.get("default"))
            if value in (None, "") and spec.get("required"):
                raise NodeError(
                    f"'{spec['label']}' is required.",
                    why=f"{self.data['name']} cannot run without it.",
                    fix=f"Choose a value for '{spec['label']}' in the inspector.",
                    code="missing_parameter",
                )
            resolved[pid] = _coerce(spec, value)
        return resolved


def _coerce(spec: dict[str, Any], value: Any) -> Any:
    if value is None:
        return None
    ptype = spec["type"]
    label = spec["label"]
    try:
        if ptype == "integer":
            if isinstance(value, bool):
                raise ValueError
            value = int(value)
        elif ptype == "number":
            value = float(value)
        elif ptype == "boolean":
            if isinstance(value, str):
                value = value.strip().lower() in {"1", "true", "yes", "on"}
            else:
                value = bool(value)
        elif ptype == "columns":
            if isinstance(value, str):
                value = [v.strip() for v in value.split(",") if v.strip()]
            value = [str(v) for v in value]
        elif ptype in {"string", "file", "column", "enum", "level"}:
            value = str(value)
    except (TypeError, ValueError) as exc:
        raise NodeError(
            f"'{label}' has an invalid value: {value!r}",
            why=f"A {ptype} is expected.",
            fix=f"Enter a valid {ptype}.",
            code="invalid_parameter",
        ) from exc
    if ptype == "enum" and spec.get("options") and value not in [str(o) for o in spec["options"]]:
        raise NodeError(
            f"'{label}' must be one of {spec['options']}",
            why=f"{value!r} is not an allowed choice.",
            fix="Pick one of the listed options.",
            code="invalid_parameter",
        )
    if ptype in {"integer", "number"}:
        lo, hi = spec.get("minimum"), spec.get("maximum")
        if (lo is not None and value < lo) or (hi is not None and value > hi):
            raise NodeError(
                f"'{label}' must be between {lo} and {hi}",
                why=f"{value} is out of range.",
                fix="Enter a value inside the allowed range.",
                code="invalid_parameter",
            )
    return value


def load_manifest(path: Path) -> NodeManifest:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ManifestError(f"{path}: invalid YAML: {exc}") from exc
    try:
        jsonschema.validate(data, node_schema())
    except jsonschema.ValidationError as exc:
        loc = "/".join(str(p) for p in exc.absolute_path)
        raise ManifestError(f"{path}: {exc.message} (at '{loc}')") from exc
    manifest = NodeManifest(data=data, path=path)
    # semantic checks beyond JSON Schema
    for kind in ("inputs", "outputs"):
        port_ids = [p["id"] for p in data.get(kind, [])]
        if len(port_ids) != len(set(port_ids)):
            raise ManifestError(f"{path}: duplicate {kind[:-1]} port ids")
    param_ids = [p["id"] for p in manifest.parameters]
    if len(param_ids) != len(set(param_ids)):
        raise ManifestError(f"{path}: duplicate parameter ids")
    for p in manifest.parameters:
        src = p.get("from_input")
        if src and src not in manifest.input_ids():
            raise ManifestError(f"{path}: parameter '{p['id']}' refers to unknown input '{src}'")
        if p["type"] == "enum" and not p.get("options"):
            raise ManifestError(f"{path}: enum parameter '{p['id']}' needs options")
        lf = p.get("levels_from")
        if lf and lf not in param_ids:
            raise ManifestError(f"{path}: parameter '{p['id']}' takes levels from unknown parameter '{lf}'")
        for dep in p.get("visible_if", {}):
            if dep not in param_ids:
                raise ManifestError(f"{path}: parameter '{p['id']}' is visible_if unknown parameter '{dep}'")
    if not (manifest.directory / data["entrypoint"]).is_file():
        raise ManifestError(f"{path}: entrypoint {data['entrypoint']} not found")
    return manifest
