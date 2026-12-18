"""Freeze the Python core with PyInstaller (--onedir) and copy it into the Tauri resources.

Usage:  uv run python scripts/release/build_sidecar.py [--skip-smoke-test]

Output: apps/desktop/src-tauri/resources/core/statflow-core(.exe) + its _internal/ folder.
A smoke test then starts the frozen engine, calls /api/health with a token and runs
Read CSV -> Describe -> Histogram plus the Phase 1 statistics nodes on the bundled sample data, and
reads the sample data back from Excel, SPSS, Stata, Parquet and SQLite files written by the dev environment.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build" / "sidecar"
TARGET = ROOT / "apps" / "desktop" / "src-tauri" / "resources" / "core"
EXE = "statflow-core.exe" if sys.platform == "win32" else "statflow-core"

# Node implementations are loaded at run time from toolboxes/ (data files to PyInstaller), and pandas
# imports its file-format engines lazily, so PyInstaller cannot see these imports by itself.
HIDDEN_IMPORTS = [
    "openpyxl",
    "pyreadstat",
    "pyarrow",
    "pyarrow.parquet",
    "sqlite3",
    "scipy.stats",
    "scipy.optimize",
    "scipy.special",
    "statsmodels.api",
    "statsmodels.stats.diagnostic",
]

EXCLUDES = [
    "tkinter",
    "matplotlib",
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
    "PyInstaller",
    "setuptools",
    "pip",
    "mypy",
    "ruff",
    "pandas.tests",
    "numpy.tests",
    "lib2to3",
]


def build() -> Path:
    import PyInstaller.__main__

    sep = os.pathsep
    args = [
        str(ROOT / "scripts" / "release" / "sidecar_entry.py"),
        "--name",
        "statflow-core",
        "--onedir",
        "--console",  # the shell starts it with CREATE_NO_WINDOW; a console build keeps stdout reliable
        "--noconfirm",
        "--clean",
        "--log-level",
        "WARN",
        "--distpath",
        str(BUILD / "dist"),
        "--workpath",
        str(BUILD / "work"),
        "--specpath",
        str(BUILD),
        "--paths",
        str(ROOT / "core"),
        "--add-data",
        f"{ROOT / 'toolboxes'}{sep}toolboxes",
        "--add-data",
        f"{ROOT / 'sample_data'}{sep}sample_data",
        "--add-data",
        f"{ROOT / 'core' / 'statflow_core' / 'nodes' / 'schema'}{sep}statflow_core/nodes/schema",
        "--collect-submodules",
        "statflow_core",
        "--collect-submodules",
        "uvicorn",
        "--collect-data",
        "jsonschema_specifications",
        "--icon",
        str(ROOT / "apps" / "desktop" / "src-tauri" / "icons" / "icon.ico"),
    ]
    for mod in EXCLUDES:
        args += ["--exclude-module", mod]
    for mod in HIDDEN_IMPORTS:
        args += ["--hidden-import", mod]
    args += ["--collect-submodules", "pyreadstat", "--collect-data", "openpyxl"]
    PyInstaller.__main__.run(args)
    out = BUILD / "dist" / "statflow-core"
    # drop Python bytecode caches of toolboxes copied as data
    for cache in out.rglob("__pycache__"):
        if "toolboxes" in cache.parts:
            shutil.rmtree(cache, ignore_errors=True)
    return out


def install(out: Path) -> None:
    if TARGET.exists():
        shutil.rmtree(TARGET)
    shutil.copytree(out, TARGET)
    (TARGET / ".gitkeep").touch()


def sample_files() -> dict[str, tuple[str, Path, dict[str, str]]]:
    """students.csv written as Excel, SPSS, Stata, Parquet and SQLite by the dev environment."""
    import sqlite3

    import pandas as pd
    import pyreadstat

    folder = BUILD / "smoke-files"
    folder.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(ROOT / "sample_data" / "students.csv")
    files = {
        "excel": ("io.read_excel", folder / "students.xlsx", {}),
        "spss": ("io.read_spss", folder / "students.sav", {}),
        "stata": ("io.read_stata", folder / "students.dta", {}),
        "parquet": ("io.read_parquet", folder / "students.parquet", {}),
        "sqlite": ("io.read_sqlite", folder / "students.sqlite", {"table": "students"}),
    }
    df.to_excel(files["excel"][1], index=False)
    plain = df.astype({c: "object" for c in df.columns if df[c].dtype.kind not in "biuf"})
    pyreadstat.write_sav(plain, files["spss"][1])
    plain.to_stata(files["stata"][1], write_index=False)
    df.to_parquet(files["parquet"][1], index=False)
    files["sqlite"][1].unlink(missing_ok=True)
    with sqlite3.connect(files["sqlite"][1]) as con:
        df.to_sql("students", con, index=False)
    return files


def smoke_test(exe: Path) -> None:
    token = "smoke-test-token"
    env = {**os.environ, "STATFLOW_TOKEN": token, "STATFLOW_DATA_DIR": str(BUILD / "smoke-userdata")}
    t0 = time.perf_counter()
    proc = subprocess.Popen(
        [str(exe), "--port", "0", "--exit-on-stdin-eof"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
    )
    try:
        assert proc.stdout is not None
        line = proc.stdout.readline().strip()
        if not line.startswith("STATFLOW_READY port="):
            raise SystemExit(f"Unexpected first line: {line!r}\n{proc.stderr.read() if proc.stderr else ''}")
        port = int(line.split("=")[1])
        base = f"http://127.0.0.1:{port}"

        def call(path: str, body: dict | None = None) -> dict:
            req = urllib.request.Request(
                base + path, headers={"X-StatFlow-Token": token, "Content-Type": "application/json"}
            )
            if body is not None:
                req.data = json.dumps(body).encode()
            for _ in range(100):
                try:
                    with urllib.request.urlopen(req, timeout=180) as r:
                        return json.loads(r.read())
                except (ConnectionError, urllib.error.URLError):
                    time.sleep(0.1)
            raise SystemExit("engine did not answer")

        health = call("/api/health")
        cold = time.perf_counter() - t0
        grade_by = {"outcome": "final_grade", "group": "tutoring"}
        hours_by_track = {"outcome": "study_hours", "group": "track"}
        downstream = [
            {"id": "d", "type": "explore.describe"},
            {"id": "h", "type": "viz.histogram", "params": {"column": "study_hours"}},
            {"id": "q", "type": "explore.data_quality"},
            {"id": "t", "type": "stats.t_test_independent", "params": grade_by},
            {"id": "a", "type": "stats.anova_oneway", "params": {"outcome": "final_grade", "group": "track"}},
            {"id": "c", "type": "stats.chi_square", "params": {"row": "track", "column": "tutoring"}},
            {"id": "k", "type": "stats.kruskal_wallis", "params": hours_by_track},
            {
                "id": "l",
                "type": "stats.linear_regression",
                "params": {"outcome": "final_grade", "predictors": ["study_hours", "track"]},
            },
            {
                "id": "g",
                "type": "stats.logistic_regression",
                "params": {"outcome": "tutoring", "event": "Yes", "predictors": ["math_score"]},
            },
            {"id": "b", "type": "viz.box_plot", "params": {"column": "final_grade", "group": "track"}},
        ]
        readers = [{"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}]
        readers += [
            {"id": f"r_{kind}", "type": node, "params": {"path": str(path), **extra}}
            for kind, (node, path, extra) in sample_files().items()
        ]
        wf = {
            "nodes": readers + downstream,
            "edges": [
                {"source": "r", "source_port": "table", "target": n["id"], "target_port": "table"}
                for n in downstream
            ],
        }
        res = call("/api/workflow/run", {"workflow": wf})["results"]
        statuses = {k: v["status"] for k, v in res.items()}
        if set(statuses.values()) != {"done"}:
            failed = {k: v.get("error") for k, v in res.items() if v["status"] != "done"}
            raise SystemExit(f"smoke test failed: {json.dumps(failed, indent=1)[:3000]}")
        slow = sorted(((v["duration_ms"], k) for k, v in res.items()), reverse=True)[:5]
        print("slowest nodes (ms):", ", ".join(f"{k} {ms:.0f}" for ms, k in slow))
        print(
            f"smoke test OK — core v{health['version']}, {health['nodes']} nodes, "
            f"cold start to first answer {cold:.2f} s, statuses {statuses}"
        )
    finally:
        assert proc.stdin is not None
        proc.stdin.close()  # exit-on-stdin-eof
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            raise SystemExit("engine did not exit after stdin closed") from None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-smoke-test", action="store_true")
    args = ap.parse_args()
    out = build()
    install(out)
    size = sum(f.stat().st_size for f in TARGET.rglob("*") if f.is_file()) / 1e6
    print(f"sidecar installed in {TARGET} ({size:.0f} MB uncompressed)")
    if not args.skip_smoke_test:
        smoke_test(TARGET / EXE)


if __name__ == "__main__":
    main()
