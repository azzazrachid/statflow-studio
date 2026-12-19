"""Fingerprints of every number StatFlow produces for the built-in templates and the i18n workflows.

``tests/regression/baseline.json`` was written with this module on the commit before the next phase started
(167d4cd); ``test_identical_results.py`` checks the current code gives the same fingerprints. Charts are left
out (their look may change); their data tables (e.g. histogram bins) are included. Numbers are kept at full
precision and compared with the reference suite's tolerance (relative 1e-6): iterative methods differ in the
last digits between platforms' maths libraries. Tables are summarised per column (numeric: count, missing,
sum, sum of absolute values, min, max; other columns: a hash of the values). Run as a script to print the
snapshot: ``uv run python -m tests.regression.snapshot > out.json``.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RELATIVE = 1e-6  # as tests/reference
ABSOLUTE = 1e-9


def _num(x: Any) -> Any:
    if isinstance(x, bool) or x is None:
        return x
    if isinstance(x, int):
        return x
    if isinstance(x, float):
        if math.isnan(x) or math.isinf(x):
            return str(x)
        return x
    if hasattr(x, "item"):  # numpy scalar
        return _num(x.item())
    if isinstance(x, dict):
        return {str(k): _num(v) for k, v in sorted(x.items(), key=lambda kv: str(kv[0]))}
    if isinstance(x, list | tuple):
        return [_num(v) for v in x]
    return str(x)


def _table(df: pd.DataFrame) -> dict[str, Any]:
    cols: dict[str, Any] = {}
    for c in df.columns:
        col = df[c]
        if pd.api.types.is_numeric_dtype(col) and not pd.api.types.is_bool_dtype(col):
            x = pd.to_numeric(col, errors="coerce").astype(float)
            valid = x[np.isfinite(x)]
            cols[str(c)] = _num(
                {
                    "n": int(valid.size),
                    "missing": int(x.isna().sum()),
                    "sum": float(valid.sum()),
                    "abs": float(valid.abs().sum()),
                    "min": float(valid.min()) if valid.size else None,
                    "max": float(valid.max()) if valid.size else None,
                }
            )
        else:
            text = json.dumps([None if pd.isna(v) else str(v) for v in col], ensure_ascii=False)
            cols[str(c)] = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    return cols


def _output(value: Any) -> Any:
    if isinstance(value, pd.DataFrame):
        return {"columns": _table(value), "shape": list(value.shape)}
    if hasattr(value, "values") and hasattr(value, "answer"):  # Report
        return {
            "values": _num(value.values),
            "answer": value.answer,
            "tables": [_num(t.rows) for t in value.tables],
        }
    return None  # charts and other display-only outputs


def same(a: Any, b: Any, path: str = "") -> list[str]:
    """Differences between two snapshots (numbers within tolerance count as equal)."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        return [] if a == b else [f"{path}: {a!r} != {b!r}"]
    if isinstance(a, int | float) and isinstance(b, int | float):
        ok = abs(a - b) <= max(RELATIVE * max(abs(a), abs(b)), ABSOLUTE)
        return [] if ok else [f"{path}: {a!r} != {b!r}"]
    if isinstance(a, dict) and isinstance(b, dict):
        if sorted(a) != sorted(b):
            return [f"{path}: keys {sorted(a)} != {sorted(b)}"]
        return [d for k in a for d in same(a[k], b[k], f"{path}.{k}")]
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path}: length {len(a)} != {len(b)}"]
        return [d for i, (x, y) in enumerate(zip(a, b, strict=True)) for d in same(x, y, f"{path}[{i}]")]
    return [] if a == b else [f"{path}: {a!r} != {b!r}"]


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
