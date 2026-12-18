"""Node contract: every manifest validates; the loader rejects broken manifests."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from statflow_core.nodes.manifest import ManifestError, load_manifest
from statflow_core.nodes.registry import NodeRegistry
from statflow_core.nodes.types import NodeError

PHASE0_NODES = {"io.read_csv", "explore.describe", "viz.histogram"}


def test_builtin_nodes_registered(registry):
    ids = {m.id for m in registry.all()}
    assert ids >= PHASE0_NODES
    assert registry.errors == []


def test_every_manifest_has_help_and_i18n(registry):
    for m in registry.all():
        assert m.data["help"]["summary"]
        assert m.data.get("i18n", "").startswith("nodes.")
        assert m.data.get("code_template", {}).get("python"), m.id
        assert m.data.get("code_template", {}).get("r"), m.id


def _write(tmp_path: Path, data: dict, impl: bool = True) -> Path:
    d = tmp_path / "tb" / "nodes" / "n"
    d.mkdir(parents=True)
    (d / "node.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    if impl:
        (d / "impl.py").write_text(
            "def run(inputs, params, ctx):\n    return {'out': 'hi'}\n", encoding="utf-8"
        )
    return d / "node.yaml"


VALID = {
    "id": "tb.n",
    "name": "N",
    "category": "explore",
    "version": "1.0.0",
    "engine": "python",
    "entrypoint": "impl.py",
    "inputs": [],
    "outputs": [{"id": "out", "type": "text"}],
    "parameters": [{"id": "k", "type": "integer", "label": "K", "default": 3, "minimum": 1, "maximum": 5}],
    "help": {"summary": "s"},
}


def test_valid_manifest_loads(tmp_path):
    m = load_manifest(_write(tmp_path, VALID))
    assert m.id == "tb.n"
    assert m.run_function()({}, {}, None) == {"out": "hi"}


@pytest.mark.parametrize(
    "patch",
    [
        {"id": "NoDot"},
        {"version": "1.0"},
        {"outputs": []},
        {"category": "nonsense"},
        {"unexpected": 1},
        {"parameters": [{"id": "e", "type": "enum", "label": "E"}]},
        {"parameters": [{"id": "c", "type": "column", "label": "C", "from_input": "nope"}]},
        {"entrypoint": "missing.py"},
    ],
)
def test_invalid_manifests_rejected(tmp_path, patch):
    with pytest.raises(ManifestError):
        load_manifest(_write(tmp_path, {**VALID, **patch}))


def test_broken_plugin_does_not_break_registry(tmp_path):
    _write(tmp_path, {**VALID, "version": "bad"})
    reg = NodeRegistry().discover([tmp_path])
    assert reg.all() == []
    assert len(reg.errors) == 1


def test_resolve_params_defaults_and_validation(tmp_path):
    m = load_manifest(_write(tmp_path, VALID))
    assert m.resolve_params({}) == {"k": 3}
    assert m.resolve_params({"k": "4"}) == {"k": 4}
    with pytest.raises(NodeError):
        m.resolve_params({"k": 9})
    with pytest.raises(NodeError):
        m.resolve_params({"zzz": 1})
    with pytest.raises(NodeError):
        m.resolve_params({"k": "abc"})
