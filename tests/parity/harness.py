"""Parity harness (brief §6.3, ADR 0024): does a node's generated code reproduce what StatFlow computed?

A case runs the node in the engine, exports the workflow up to that node as a Python or R script, appends
lines that print the compared numbers (``PARITY key=value``) or write the output table, runs the script, and
compares with the engine at the level the node's manifest declares:

* exact: relative difference ≤ 1e-8   * tolerance: ≤ the declared tolerance
* approximate / not declared: measured and reported, never fails     * not_available: not run
"""

from __future__ import annotations

import io
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from statflow_core.codegen import _var, export
from statflow_core.codegen.inspect import claim
from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.graph.executor import topological_order
from statflow_core.nodes.registry import NodeRegistry, get_registry

CASES = Path(__file__).with_name("cases.yaml")
LANGS = ("python", "r")
TIMEOUT = 180
_ENGINE = threading.Lock()  # engine runs one at a time; the scripts run in parallel


def rscript() -> str | None:
    env = os.environ.get("STATFLOW_RSCRIPT")
    if env:
        return env
    found = shutil.which("Rscript")
    if found:
        return found
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "R"
    hits = sorted(base.glob("R-*/bin/Rscript.exe")) if base.is_dir() else []
    return str(hits[-1]) if hits else None


@dataclass
class Outcome:
    case: str
    node: str
    lang: str
    level: str
    tolerance: float | None
    diffs: dict[str, float] = field(default_factory=dict)  # key -> relative difference
    error: str | None = None
    skipped: str | None = None

    @property
    def max_diff(self) -> float:
        return max(self.diffs.values(), default=0.0)

    @property
    def enforced(self) -> bool:
        return self.level in ("exact", "tolerance")

    @property
    def passed(self) -> bool:
        if self.skipped or not self.enforced:
            return True
        return self.error is None and self.max_diff <= (self.tolerance or 0.0)


def load_cases() -> list[dict[str, Any]]:
    data = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    return list(data["cases"])


def rel_diff(a: float, b: float) -> float:
    if (
        a is None
        or b is None
        or (isinstance(a, float) and math.isnan(a)) != (isinstance(b, float) and math.isnan(b))
    ):
        return math.inf
    if isinstance(a, float) and math.isnan(a):
        return 0.0
    scale = max(abs(a), abs(b))
    return 0.0 if abs(a - b) <= 1e-12 else abs(a - b) / scale


def _workflow(case: dict[str, Any], registry: NodeRegistry) -> Workflow:
    data = case.get("data", "sample://students.csv")
    if not registry.get(case["node"]).inputs:
        return Workflow.model_validate(
            {"nodes": [{"id": "n", "type": case["node"], "params": case.get("params", {})}]}
        )
    return Workflow.model_validate(
        {
            "nodes": [
                {"id": "src", "type": "io.read_csv", "params": {"path": data}},
                {"id": "n", "type": case["node"], "params": case.get("params", {})},
            ],
            "edges": [{"source": "src", "source_port": "table", "target": "n", "target_port": "table"}],
        }
    )


def _value(values: dict[str, Any], key: str) -> float:
    v = values[key]
    return float(v)


def _table_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise a table through CSV, as both scripts write theirs."""
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    buf.seek(0)
    return pd.read_csv(buf, keep_default_na=True)


def compare_tables(engine: pd.DataFrame, other: pd.DataFrame) -> dict[str, float]:
    a, b = _table_frame(engine), other
    if a.shape != b.shape:
        return {"shape": math.inf}
    if list(map(str, a.columns)) != list(map(str, b.columns)):
        return {"columns": math.inf}
    diffs: dict[str, float] = {}
    for col in a.columns:
        x, y = a[col], b[col]
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            d = max((rel_diff(float(p), float(q)) for p, q in zip(x, y, strict=True)), default=0.0)
        else:
            same = (x.isna() & y.isna()) | (x.astype(str) == y.astype(str))
            d = 0.0 if bool(same.all()) else math.inf
        diffs[str(col)] = d
    return diffs


PY_PRINT = 'print("PARITY {key}=" + repr(float({expr})))'
R_PRINT = 'cat(sprintf("PARITY {key}=%.17g\\n", as.numeric({expr})))'


def run_case(case: dict[str, Any], lang: str, registry: NodeRegistry | None = None) -> Outcome:
    registry = registry or get_registry()
    manifest = registry.get(case["node"])
    c = claim(manifest, lang, case.get("params", {}))
    out = Outcome(case["id"], case["node"], lang, c["level"], c.get("tolerance"))
    compare = {k: v[lang] for k, v in (case.get("compare") or {}).items() if lang in v}
    table = bool(case.get("table")) and lang in case.get("table_langs", LANGS)
    if c["level"] == "not_available":
        out.skipped = "no code template"
        return out
    if not compare and not table:
        out.skipped = f"no {lang} comparison in this case"
        return out
    exe = sys.executable if lang == "python" else rscript()
    if exe is None:
        out.skipped = "R is not installed"
        return out
    wf = _workflow(case, registry)
    with _ENGINE:
        result = Executor(registry, OutputCache()).run(wf)["n"]
        if result.status not in ("done", "cached"):
            out.error = f"engine: {result.error}"
            return out
        variable = _var(case["node"], len(topological_order(wf)))
        script = export(wf, lang, title=case["id"], registry=registry)
    with tempfile.TemporaryDirectory(prefix="statflow parity é ") as tmp:
        table_path = Path(tmp) / "out.csv"
        lines = [script, ""]
        for key, expr in compare.items():
            pattern = PY_PRINT if lang == "python" else R_PRINT
            lines.append(pattern.format(key=key, expr=expr.replace("{out}", variable)))
        if table:
            target = table_path.as_posix()
            if lang == "python":
                lines.append(f'{variable}.to_csv(r"{target}", index=False)')
            else:
                lines.append(
                    f'write.csv({variable}, "{target}", row.names = FALSE, fileEncoding = "UTF-8", na = "")'
                )
        path = Path(tmp) / ("script.py" if lang == "python" else "script.R")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        env = {**os.environ, "MPLBACKEND": "Agg", "PYTHONIOENCODING": "utf-8"}
        try:
            proc = subprocess.run(
                [exe, str(path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=TIMEOUT,
                cwd=tmp,
                env=env,
                check=False,
            )
        except subprocess.TimeoutExpired:
            out.error = "timed out"
            return out
        if proc.returncode != 0:
            message = (proc.stderr or proc.stdout).strip()
            package = re.search(r"there is no package called .(\w+)", message)
            if package and not os.environ.get("STATFLOW_REQUIRE_R"):
                out.skipped = f"R package {package[1]} is not installed"
                return out
            out.error = message[-1500:]
            return out
        got = {m[1]: float(m[2]) for m in re.finditer(r"^PARITY (\S+)=(\S+)$", proc.stdout, re.M)}
        values = result.outputs["report"].values if "report" in result.outputs else {}
        for key in compare:
            if key not in got:
                out.diffs[key] = math.inf
                continue
            out.diffs[key] = rel_diff(_value(values, key), got[key])
        if table:
            other = pd.read_csv(table_path, keep_default_na=True) if table_path.exists() else pd.DataFrame()
            engine_table = result.outputs[case.get("port", "table")]
            out.diffs.update({f"table.{k}": v for k, v in compare_tables(engine_table, other).items()})
    return out


def run_all(cases: list[dict[str, Any]] | None = None, workers: int | None = None) -> list[Outcome]:
    cases = cases if cases is not None else load_cases()
    registry = get_registry()
    jobs = [(case, lang) for case in cases for lang in LANGS]
    with ThreadPoolExecutor(max_workers=workers or min(8, (os.cpu_count() or 2))) as pool:
        return list(pool.map(lambda job: run_case(job[0], job[1], registry), jobs))
