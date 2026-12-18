from __future__ import annotations

from pathlib import Path

import pytest

from statflow_core.graph import Executor, OutputCache
from statflow_core.nodes.registry import get_registry

ROOT = Path(__file__).resolve().parents[1]
STUDENTS = ROOT / "sample_data" / "students.csv"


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
