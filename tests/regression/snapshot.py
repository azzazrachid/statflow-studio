"""Fingerprints of every number StatFlow produces for the built-in templates and the i18n workflows.

``tests/regression/baseline.json`` was written with this module on the commit before the next phase started
(167d4cd); ``test_identical_results.py`` checks the current code gives the same fingerprints. Charts are left
out (their look may change); their data tables (e.g. histogram bins) are included. Run as a script to print
the snapshot: ``uv run python -m tests.regression.snapshot > out.json``.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DIGITS = 9  # significant digits compared (well above any reported precision)


def _num(x: Any) -> Any:
    if isinstance(x, bool) or x is None:
        return x
    if isinstance(x, int):
        return x
    if isinstance(x, float):
        if math.isnan(x) or math.isinf(x):
            return str(x)
        return float(f"{x:.{DIGITS}g}")
    if hasattr(x, "item"):  # numpy scalar
        return _num(x.item())
    if isinstance(x, dict):
        return {str(k): _num(v) for k, v in sorted(x.items(), key=lambda kv: str(kv[0]))}
    if isinstance(x, list | tuple):
        return [_num(v) for v in x]
    return str(x)


def _table(df: pd.DataFrame) -> str:
    rows = [[_num(v) if not pd.isna(v) else None for v in row] for row in df.itertuples(index=False)]
    body = json.dumps({"columns": [str(c) for c in df.columns], "rows": rows}, sort_keys=True, default=str)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]


def _output(value: Any) -> Any:
    if isinstance(value, pd.DataFrame):
        return {"table": _table(value), "shape": list(value.shape)}
    if hasattr(value, "values") and hasattr(value, "answer"):  # Report
        return {
            "values": _num(value.values),
            "answer": value.answer,
            "tables": [_num(t.rows) for t in value.tables],
        }
    return None  # charts and other display-only outputs


def workflows() -> list[tuple[str, dict[str, Any]]]:
    out = []
    for path in sorted((ROOT / "templates").glob("*.sflow")):
        out.append((path.stem, json.loads(path.read_text(encoding="utf-8"))["workflow"]))
    extra = json.loads((ROOT / "tests" / "unit" / "i18n_workflows.json").read_text(encoding="utf-8"))
    out += [(f"i18n_{i}", w) for i, w in enumerate(extra)]
    return out


def snapshot() -> dict[str, Any]:
    from statflow_core.graph import Executor, OutputCache, Workflow
    from statflow_core.nodes.registry import get_registry

    reg = get_registry()
    result: dict[str, Any] = {}
    for name, wf in workflows():
        res = Executor(reg, OutputCache()).run(Workflow.model_validate(wf))
        nodes = {}
        for nid, r in sorted(res.items()):
            outs = {k: _output(v) for k, v in sorted((r.outputs or {}).items())}
            nodes[nid] = {
                "status": r.status,
                "outputs": {k: v for k, v in outs.items() if v is not None},
                "interpretation": (r.info or {}).get("interpretation"),
            }
        result[name] = nodes
    return result


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    json.dump(snapshot(), sys.stdout, indent=1, ensure_ascii=False, sort_keys=True)
