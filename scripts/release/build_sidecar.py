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
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build" / "sidecar"
TARGET = ROOT / "apps" / "desktop" / "src-tauri" / "resources" / "core"
EXE = "statflow-core.exe" if sys.platform == "win32" else "statflow-core"

# Node implementations are loaded at run time from toolboxes/ (data files to PyInstaller), and pandas
# imports its file-format engines lazily, so PyInstaller cannot see these imports by itself.
HIDDEN_IMPORTS = [
    "matplotlib.backends.backend_agg",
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
    "statsmodels.stats.multitest",
    "statsmodels.stats.oneway",
    "statsmodels.stats.power",
    # Phase 2: reports, Flow Guide providers, OS keychain (backends are found through entry points)
    "docx",
    "fpdf",
    "uharfbuzz",
    "jinja2.sandbox",
    "anthropic",
    "keyring",
    "keyring.backends.Windows",
    "keyring.backends.macOS",
    "keyring.backends.SecretService",
    "jsonschema",
    # next phase Stage 2: logistic regression Predict mode (scikit-learn pipeline, ADR 0026)
    "statflow_core.stats.predict",
    "statflow_core.stats.roc",
    "sklearn.compose",
    "sklearn.impute",
    "sklearn.linear_model",
    "sklearn.model_selection",
    "sklearn.pipeline",
    "sklearn.preprocessing",
    "sklearn.utils._typedefs",
    "sklearn.utils._heap",
    "sklearn.utils._sorting",
    "sklearn.utils._vector_sentinel",
    "sklearn.neighbors._partition_nodes",
]

# Packages whose installed metadata is read at run time (versions quoted in reports, keyring entry points).
# metadata also feeds the code inspector's Dependencies tab (versions and licences)
COPY_METADATA = [
    "pandas",
    "scipy",
    "statsmodels",
    "numpy",
    "scikit-learn",
    "keyring",
    "anthropic",
    "statflow-core",
]

EXCLUDES = [
    "tkinter",
    "matplotlib.backends.backend_tkagg",  # matplotlib is kept (workspace plots, ADR 0029): files only
    "matplotlib.backends.backend_qtagg",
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
        # the code inspector shows the helper modules a node calls: the sources the bytecode was built from
        "--add-data",
        f"{ROOT / 'core' / 'statflow_core'}{sep}core_src/statflow_core",
        "--add-data",
        f"{ROOT / 'sample_data'}{sep}sample_data",
        "--add-data",
        f"{ROOT / 'core' / 'statflow_core' / 'nodes' / 'schema'}{sep}statflow_core/nodes/schema",
        "--add-data",
        f"{ROOT / 'knowledge'}{sep}knowledge",
        "--add-data",
        f"{ROOT / 'templates'}{sep}templates",
        "--add-data",
        f"{ROOT / 'hub'}{sep}hub",
        "--add-data",
        f"{ROOT / 'core' / 'statflow_core' / 'reports' / 'fonts'}{sep}statflow_core/reports/fonts",
        "--add-data",
        f"{ROOT / 'core' / 'statflow_core' / 'study' / 'i18n'}{sep}statflow_core/study/i18n",
        "--add-data",
        f"{ROOT / 'core' / 'statflow_core' / 'reports' / 'report.css'}{sep}statflow_core/reports",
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
    for pkg in COPY_METADATA:
        args += ["--copy-metadata", pkg]
    args += ["--collect-submodules", "pyreadstat", "--collect-data", "openpyxl", "--collect-data", "docx"]
    args += ["--collect-data", "fpdf", "--collect-submodules", "keyring.backends"]
    PyInstaller.__main__.run(args)
    out = BUILD / "dist" / "statflow-core"
    # drop Python bytecode caches of toolboxes copied as data
    for cache in out.rglob("__pycache__"):
        if "toolboxes" in cache.parts or "core_src" in cache.parts:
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


def smoke_phase2(call: Any, wf: dict) -> str:
    """Templates (survey toolbox), Flow Guide with AI off, keychain backend, reports and code export."""
    import base64

    templates = call("/api/templates")
    if {t["id"] for t in templates} < {"questionnaire", "compare_groups", "relationships"}:
        raise SystemExit(f"templates missing: {templates}")
    for t in templates:
        tpl = call(f"/api/templates/{t['id']}")
        res = call("/api/workflow/run", {"workflow": tpl["workflow"]})["results"]
        bad = {k: v.get("error") for k, v in res.items() if v["status"] not in ("done", "cached")}
        if bad:
            raise SystemExit(f"template {t['id']} failed: {json.dumps(bad)[:2000]}")
    reader = {"nodes": wf["nodes"][:1], "edges": []}
    ask = call(
        "/api/guide/ask",
        {
            "workflow": reader,
            "question": "Do students who attended tutoring get better final grades?",
            "provider": "off",
        },
    )
    if not ask.get("plan") or not ask.get("actions"):
        raise SystemExit(f"guide failed: {json.dumps(ask)[:2000]}")
    settings = call("/api/guide/settings")
    if "has_key" not in settings:
        raise SystemExit(f"guide settings failed: {settings}")
    sizes = []
    for fmt, lang in (("docx", "en"), ("html", "fr"), ("pdf", "ar")):
        out = call(
            "/api/export/report", {"workflow": wf, "format": fmt, "language": lang, "title": "Smoke é ع"}
        )
        data = base64.b64decode(out["content_base64"])
        if len(data) < 2000:
            raise SystemExit(f"{fmt} report too small: {len(data)} bytes")
        sizes.append(f"{fmt} {len(data) // 1024} KB")
    for lang in ("python", "r", "quarto"):
        if "final_grade" not in call("/api/export/code", {"workflow": wf, "language": lang})["content"]:
            raise SystemExit(f"{lang} code export is missing the analysis")
    return f"{len(templates)} templates ran, guide proposed {ask['plan']['goal']}, reports {', '.join(sizes)}"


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
        phase2 = smoke_phase2(call, wf)
        slow = sorted(((v["duration_ms"], k) for k, v in res.items()), reverse=True)[:5]
        print("slowest nodes (ms):", ", ".join(f"{k} {ms:.0f}" for ms, k in slow))
        print(
            f"smoke test OK — core v{health['version']}, {health['nodes']} nodes, "
            f"cold start to first answer {cold:.2f} s, statuses {statuses}"
        )
        print("phase 2 checks OK:", phase2)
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
