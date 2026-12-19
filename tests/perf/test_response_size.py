"""Guards against outputs that grow with the data (the UI receives previews, never whole tables).

Full timings: scripts/metrics/performance.py → docs/benchmarks/performance.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.nodes.registry import get_registry

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "metrics"))
import performance


def test_response_does_not_grow_with_rows(odd_dir):
    sizes = []
    for rows in (2_000, 20_000):
        path = odd_dir / f"données {rows}.csv"
        performance.make_csv(path, rows, 12)
        ex = Executor(get_registry(), OutputCache())
        res = ex.run(Workflow.model_validate(performance.workflow(path)))
        assert all(r.status == "done" for r in res.values()), {k: r.error for k, r in res.items()}
        sizes.append(len(json.dumps({k: r.to_dict() for k, r in res.items()}, default=str)))
        misses = ex.cache.misses
        ex.run(Workflow.model_validate(performance.workflow(path)))
        assert ex.cache.misses == misses  # nothing recomputed
    # ten times more rows: the response may grow a little (residual plot fills up), never tenfold
    assert sizes[1] < 3 * sizes[0] and sizes[1] < 1_000_000
