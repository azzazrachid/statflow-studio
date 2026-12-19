"""The Appendix D benchmark: scenario format, distribution and a smoke run of the runner (AI off)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("guide_eval_run", ROOT / "scripts" / "guide_eval" / "run.py")
assert spec and spec.loader
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

DISTRIBUTION = {
    "descriptive": 8,
    "two_groups": 8,
    "three_plus_groups": 6,
    "association": 8,
    "regression": 8,
    "survey": 6,
    "must_warn": 6,
}


def test_fifty_scenarios_with_appendix_d_distribution(registry):
    scenarios = runner.load_scenarios()
    assert len(scenarios) == 50
    counts: dict[str, int] = {}
    for s in scenarios:
        counts[s["category"]] = counts.get(s["category"], 0) + 1
        assert (ROOT / s["dataset"]).exists(), s["id"]
        for m in s["expected_methods"] + s["accepted_alternatives"]:
            assert m in registry, (s["id"], m)
        assert set(s["must_mention"]) <= set(runner.CONCEPTS), s["id"]
    assert counts == DISTRIBUTION
    assert all(s["must_warn"] for s in scenarios if s["category"] == "must_warn")


def test_runner_smoke(registry, executor):
    by_id = {s["id"]: s for s in runner.load_scenarios()}
    rows = [runner.evaluate(by_id[i], None, registry, executor) for i in ("S009", "S039", "S045")]
    assert all(r["method_ok"] for r in rows)
    assert rows[2]["warn_ok"] is True
    assert all(r["ungrounded_after"] == 0 for r in rows)
