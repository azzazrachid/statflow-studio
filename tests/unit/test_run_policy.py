"""Run policy (brief §5.3): under manual runs, heavy nodes wait for ▶; light nodes still run."""

from __future__ import annotations

import numpy as np
import pandas as pd

from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.graph.executor import HEAVY_ROWS
from statflow_core.nodes.registry import get_registry

REG = get_registry()


def _wf(path):
    return Workflow.model_validate(
        {
            "nodes": [
                {"id": "r", "type": "io.read_csv", "params": {"path": str(path)}},
                {"id": "d", "type": "explore.describe", "params": {}},
                {"id": "f", "type": "prep.filter", "params": {"condition": "x > 0"}},
            ],
            "edges": [
                {"source": "r", "source_port": "table", "target": "d", "target_port": "table"},
                {"source": "r", "source_port": "table", "target": "f", "target_port": "table"},
            ],
        }
    )


def test_heavy_nodes_wait_and_run_on_request(odd_dir):
    path = odd_dir / "grand fichier é.csv"
    rng = np.random.default_rng(1)
    pd.DataFrame({"x": rng.normal(size=HEAVY_ROWS + 1)}).to_csv(path, index=False)
    ex = Executor(REG, OutputCache())
    res = ex.run(_wf(path), manual=True)
    assert res["r"].status == "done"  # the reader has no table input: light
    assert res["d"].status == "pending" and res["d"].error["code"] == "waiting_for_run"
    assert res["f"].status == "pending"
    forced = ex.run(_wf(path), manual=True, force=["d"])
    assert forced["d"].status == "done" and forced["f"].status == "pending"
    again = ex.run(_wf(path), manual=True)
    assert again["d"].status == "cached"  # already computed: shown, not held back
    assert ex.run(_wf(path))["f"].status == "done"  # automatic policy runs everything


def test_small_data_runs_under_manual_policy(odd_dir):
    path = odd_dir / "petit.csv"
    pd.DataFrame({"x": [1.0, -1.0, 2.0]}).to_csv(path, index=False)
    res = Executor(REG, OutputCache()).run(_wf(path), manual=True)
    assert {k: r.status for k, r in res.items()} == {"r": "done", "d": "done", "f": "done"}
