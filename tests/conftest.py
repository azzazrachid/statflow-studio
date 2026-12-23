from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path

import pytest

# The node registry is cached and some test modules build it at import time, before any fixture runs:
# point the user folder at a throwaway directory first, so custom nodes or templates left in the real
# user folder (by the e2e tests or the app) never leak into the Python tests.
_SESSION_USER_DIR = tempfile.mkdtemp(prefix="statflow-tests-")
os.environ["STATFLOW_DATA_DIR"] = _SESSION_USER_DIR
atexit.register(shutil.rmtree, _SESSION_USER_DIR, ignore_errors=True)

from statflow_core.graph import Executor, OutputCache  # noqa: E402
from statflow_core.nodes.registry import get_registry  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STUDENTS = ROOT / "sample_data" / "students.csv"
SURVEY = ROOT / "sample_data" / "survey.csv"


@pytest.fixture(autouse=True)
def _isolated_user_dir(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STATFLOW_DATA_DIR", str(tmp_path_factory.mktemp("userdata")))


@pytest.fixture
def registry():
    return get_registry()


@pytest.fixture
def executor(registry):
    return Executor(registry, OutputCache())


def wf(nodes: list[dict], edges: list[tuple[str, str, str, str]] = ()) -> dict:
    return {
        "nodes": nodes,
        "edges": [{"source": s, "source_port": sp, "target": t, "target_port": tp} for s, sp, t, tp in edges],
    }


def run_node(node_id: str, inputs: dict, params: dict | None = None):
    """Run one node directly (no executor) and return (outputs, context)."""
    from statflow_core.nodes.types import NodeContext

    m = get_registry().get(node_id)
    ctx = NodeContext(node_id="t", manifest_dir=m.directory, data_dir=Path("."), manifest=m.data)
    out = m.run_function()(inputs, m.resolve_params(params or {}), ctx)
    return out, ctx


@pytest.fixture
def odd_dir(tmp_path: Path) -> Path:
    """A folder whose name has spaces, Arabic and French characters (CLAUDE.md convention)."""
    d = tmp_path / "Données étudiants بيانات"
    d.mkdir()
    return d
