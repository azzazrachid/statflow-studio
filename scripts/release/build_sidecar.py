"""Freeze the Python core with PyInstaller (--onedir) and copy it into the Tauri resources.

Usage:  uv run python scripts/release/build_sidecar.py [--skip-smoke-test]

Output: apps/desktop/src-tauri/resources/core/statflow-core(.exe) + its _internal/ folder.
A smoke test then starts the frozen engine, calls /api/health with a token and runs
Read CSV -> Describe -> Histogram on the bundled sample data.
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
    "pydoc",
    "lib2to3",
    "unittest",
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
                    with urllib.request.urlopen(req, timeout=30) as r:
                        return json.loads(r.read())
                except (ConnectionError, urllib.error.URLError):
                    time.sleep(0.1)
            raise SystemExit("engine did not answer")

        health = call("/api/health")
        cold = time.perf_counter() - t0
        wf = {
            "nodes": [
                {"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
                {"id": "d", "type": "explore.describe"},
                {"id": "h", "type": "viz.histogram", "params": {"column": "study_hours"}},
            ],
            "edges": [
                {"source": "r", "source_port": "table", "target": "d", "target_port": "table"},
                {"source": "r", "source_port": "table", "target": "h", "target_port": "table"},
            ],
        }
        res = call("/api/workflow/run", {"workflow": wf})["results"]
        statuses = {k: v["status"] for k, v in res.items()}
        if set(statuses.values()) != {"done"}:
            raise SystemExit(f"smoke test failed: {json.dumps(res, indent=1)[:2000]}")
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
