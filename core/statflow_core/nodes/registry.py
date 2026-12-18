"""Discover node manifests in toolbox directories."""

from __future__ import annotations

import logging
from functools import cache
from pathlib import Path

from statflow_core.nodes.manifest import ManifestError, NodeManifest, load_manifest
from statflow_core.paths import toolbox_dirs

log = logging.getLogger(__name__)


class NodeRegistry:
    def __init__(self) -> None:
        self._nodes: dict[str, NodeManifest] = {}
        self.errors: list[str] = []

    def register(self, manifest: NodeManifest) -> None:
        if manifest.id in self._nodes:
            raise ManifestError(
                f"Duplicate node id {manifest.id}: {manifest.path} and {self._nodes[manifest.id].path}"
            )
        self._nodes[manifest.id] = manifest

    def discover(self, roots: list[Path]) -> NodeRegistry:
        for root in roots:
            for path in sorted(root.glob("*/nodes/*/node.yaml")):
                try:
                    self.register(load_manifest(path))
                except ManifestError as exc:
                    # a broken plugin must not take the app down
                    log.error("Skipping node: %s", exc)
                    self.errors.append(str(exc))
        return self

    def get(self, node_id: str) -> NodeManifest:
        try:
            return self._nodes[node_id]
        except KeyError:
            raise KeyError(f"Unknown node type '{node_id}'") from None

    def __contains__(self, node_id: object) -> bool:
        return node_id in self._nodes

    def all(self) -> list[NodeManifest]:
        return [self._nodes[k] for k in sorted(self._nodes)]


@cache
def get_registry() -> NodeRegistry:
    return NodeRegistry().discover(toolbox_dirs())
