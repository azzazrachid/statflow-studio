"""StatFlow Hub library: the bundled official workflows plus the ones this user installed.

A package is an ordinary ``.sflow`` project with its metadata in ``hub/index.json``. Installing copies it
to ``<user data>/hub`` and records it in ``installed.json``; compatibility is checked against the node
registry and the app version before anything is installed. Nothing is downloaded here: the index is local.
"""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from statflow_core import __version__
from statflow_core.hub.models import HubWorkflow
from statflow_core.nodes.registry import NodeRegistry, get_registry
from statflow_core.paths import hub_dir, resource_root, user_data_dir
from statflow_core.project.sflow import ProjectFile, ProjectFormatError, load_project


class HubError(ValueError):
    """A workflow that cannot be installed: unknown, incompatible or invalid."""


def version_tuple(text: str) -> tuple[int, ...]:
    """'1.0.0-4' → (1, 0, 0, 4); non-digits are separators."""
    out: list[int] = []
    for part in str(text).replace("-", ".").replace("+", ".").split("."):
        digits = "".join(c for c in part if c.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out)


def at_least(app: str, required: str) -> bool:
    return version_tuple(app) >= version_tuple(required)


class HubLibrary:
    def __init__(
        self,
        directory: Path | None = None,
        index_path: Path | None = None,
        registry: NodeRegistry | None = None,
    ):
        self.directory = directory or user_data_dir() / "hub"
        self.index_path = index_path or hub_dir() / "index.json"
        self.registry = registry or get_registry()

    # ------------------------------------------------------------------ reading
    def _official(self) -> list[HubWorkflow]:
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        out = []
        for item in data if isinstance(data, list) else []:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            w = HubWorkflow.from_dict(item)
            w.path = str(resource_root() / w.file) if w.file else ""
            out.append(w)
        return out

    def _installed_meta(self) -> dict[str, dict[str, Any]]:
        try:
            data = json.loads((self.directory / "installed.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {str(d["id"]): d for d in data if isinstance(d, dict) and d.get("id")}

    def _save_meta(self, meta: dict[str, dict[str, Any]]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        ordered = [meta[k] for k in sorted(meta)]
        (self.directory / "installed.json").write_text(
            json.dumps(ordered, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def installed(self) -> list[HubWorkflow]:
        out = []
        for wid, meta in sorted(self._installed_meta().items()):
            path = self.directory / str(meta.get("file") or f"{wid}.sflow")
            if not path.is_file():
                continue
            w = HubWorkflow.from_dict(meta)
            w.installed = True
            w.path = str(path)
            out.append(w)
        return out

    def all(self) -> list[HubWorkflow]:
        installed = {w.id: w for w in self.installed()}
        out = []
        for w in self._official():
            if w.id in installed:
                w.installed = True
                w.installed_at = installed[w.id].installed_at
            out.append(w)
        known = {w.id for w in out}
        return out + [w for w in installed.values() if w.id not in known]

    def search(self, query: str = "", category: str = "", method: str = "") -> list[HubWorkflow]:
        needle = query.strip().lower()
        out = []
        for w in self.all():
            if category and w.category != category:
                continue
            if method and method.lower() not in [m.lower() for m in w.methods]:
                continue
            haystack = " ".join([w.id, w.title, w.description, w.category, *w.methods, *w.keywords]).lower()
            if needle and needle not in haystack:
                continue
            out.append(w)
        return out

    def categories(self) -> list[str]:
        return sorted({w.category for w in self.all()})

    def methods(self) -> list[str]:
        return sorted({m for w in self.all() for m in w.methods})

    def get(self, workflow_id: str) -> HubWorkflow:
        for w in self.all():
            if w.id == workflow_id:
                return w
        raise HubError(f"Unknown workflow '{workflow_id}'.")

    def project(self, workflow_id: str) -> ProjectFile:
        path = Path(self.get(workflow_id).path)
        try:
            return load_project(path)
        except (ProjectFormatError, OSError) as exc:
            raise HubError(f"'{workflow_id}' is not a valid StatFlow project: {exc}") from exc

    def missing_nodes(self, workflow_id: str) -> list[str]:
        project = self.project(workflow_id)
        return sorted({n.type for n in project.workflow.nodes if n.type not in self.registry})

    # ------------------------------------------------------------------ installing
    def install(self, workflow_id: str) -> HubWorkflow:
        w = self.get(workflow_id)
        if w.min_app_version and not at_least(__version__, w.min_app_version):
            raise HubError(
                f"'{w.title}' needs StatFlow Studio {w.min_app_version} or newer (this is {__version__})."
            )
        missing = self.missing_nodes(workflow_id)
        if missing:
            raise HubError("This workflow needs nodes that are not installed: " + ", ".join(missing) + ".")
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / f"{w.id}.sflow"
        shutil.copyfile(Path(w.path), target)
        meta = self._installed_meta()
        w.installed = True
        w.installed_at = datetime.now(UTC).isoformat(timespec="seconds")
        w.path = str(target)
        meta[w.id] = {**w.to_dict(), "file": target.name}
        self._save_meta(meta)
        return w

    def uninstall(self, workflow_id: str) -> bool:
        meta = self._installed_meta()
        if workflow_id not in meta:
            return False
        (self.directory / str(meta[workflow_id].get("file") or f"{workflow_id}.sflow")).unlink(
            missing_ok=True
        )
        meta.pop(workflow_id)
        self._save_meta(meta)
        return True
