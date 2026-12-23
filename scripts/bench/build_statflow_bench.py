"""Build the StatFlow-Bench dataset (Phase 4): the 50 evaluation scenarios, their data and a manifest.

The scenarios come from ``tests/guide_eval/scenarios`` (Appendix D of the specification); each keeps its
question, expected plan, reference methods and warnings, and its dataset path is rewritten to ``data/`` so
the folder is self-contained. Deterministic: running it twice gives the same files and hashes.

    uv run python scripts/bench/build_statflow_bench.py
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tests" / "guide_eval" / "scenarios"
TARGET = ROOT / "bench" / "statflow-bench"


def main() -> int:
    scenarios = sorted(SOURCE.glob("S*.yaml"))
    if len(scenarios) != 50:
        raise SystemExit(f"expected 50 scenarios, found {len(scenarios)}")
    for sub in ("scenarios", "data"):
        folder = TARGET / sub
        if folder.is_dir():
            shutil.rmtree(folder)
        folder.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    data: dict[str, Path] = {}
    for path in scenarios:
        case = yaml.safe_load(path.read_text(encoding="utf-8"))
        source = ROOT / str(case["dataset"])
        if not source.is_file():
            raise SystemExit(f"{path.name}: dataset not found: {source}")
        data[source.name] = source
        case["dataset"] = f"data/{source.name}"
        out = TARGET / "scenarios" / path.name
        out.write_text(yaml.safe_dump(case, sort_keys=False, allow_unicode=True), encoding="utf-8")
        files[f"scenarios/{out.name}"] = hashlib.sha256(out.read_bytes()).hexdigest()
    for name, source in sorted(data.items()):
        copied = TARGET / "data" / name
        shutil.copyfile(source, copied)
        files[f"data/{name}"] = hashlib.sha256(copied.read_bytes()).hexdigest()
    manifest = {
        "name": "StatFlow-Bench",
        "version": 1,
        "licence": "CC-BY-4.0",
        "scenarios": len(scenarios),
        "files": dict(sorted(files.items())),
    }
    (TARGET / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(scenarios)} scenarios, {len(data)} datasets -> {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
