"""Multi-agent benchmark (plan Stage 4): scenario validity, debate scoring, CSV merge, verdict rule."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "agents_benchmark", ROOT / "scripts" / "agents" / "benchmark.py"
)
assert _spec is not None and _spec.loader is not None
bench = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bench)


def _scenario(**kw):
    base = {
        "id": "T1",
        "category": "harder_design",
        "language": "en",
        "expected_plan": {"goal": "compare_groups", "outcome": "x", "grouping": "g"},
        "expected_methods": ["stats.t_test_independent"],
        "accepted_alternatives": ["stats.mann_whitney"],
        "must_warn": ["causal_language"],
        "_set": "harder",
    }
    return {**base, **kw}


def _debate(method="stats.t_test_independent", warnings=(), plan=None, **kw):
    return {
        "plan": plan or {"goal": "compare_groups", "outcome": "x", "group": "g"},
        "seconds": 2.5,
        "model_calls": kw.get("calls", 0),
        "rounds": 1,
        "stop_reason": "consensus",
        "card": {
            "method": {"node": method} if method else None,
            "warnings": [{"code": c} for c in warnings],
            "unresolved": [{"code": c} for c in kw.get("unresolved", ())],
        },
    }


def test_debate_row_scores_plan_method_and_warnings():
    row = bench.debate_row(_scenario(), _debate(warnings=["causal_language"]), "off")
    assert (row["plan_ok"], row["method_ok"], row["warn_ok"]) == ("true", "true", "true")
    poor = bench.debate_row(
        _scenario(), _debate(method="stats.anova_oneway", warnings=[], plan={"goal": "describe"}), "multi"
    )
    assert (poor["plan_ok"], poor["method_ok"], poor["warn_ok"]) == ("false", "false", "false")
    accepted = bench.debate_row(_scenario(must_warn=[]), _debate(method="stats.mann_whitney"), "off")
    assert accepted["method_ok"] == "true" and accepted["warn_ok"] == ""


def test_debate_row_no_available_method_and_design_warning():
    s = _scenario(expected_plan={}, expected_methods=[], must_warn=["dependence"])
    ok = bench.debate_row(s, _debate(method=None, warnings=["dependence"]), "off")
    assert ok["method_ok"] == "true" and ok["warn_ok"] == "true"
    bad = bench.debate_row(s, _debate(method="explore.describe", unresolved=["dependence"]), "off")
    assert bad["method_ok"] == "false"  # recommending anything scores wrong; the flag alone is not enough
    assert bad["warn_ok"] == "true"  # unresolved objection codes count as flagged


def test_merge_rows_replaces_same_mode_set_id():
    a = {"mode": "off", "set": "harder", "id": "H01", "method_ok": "false"}
    b = {"mode": "off", "set": "harder", "id": "H01", "method_ok": "true"}
    c = {"mode": "multi", "set": "harder", "id": "H01", "method_ok": "true"}
    assert bench.merge_rows([a, c], [b]) == [c, b]  # sorted by (set, mode, id)


def _row(mode, sid, method_ok, warn_ok=""):
    return {
        "mode": mode,
        "set": "harder",
        "id": sid,
        "category": "x",
        "language": "en",
        "plan_ok": "true",
        "method_ok": method_ok,
        "warn_ok": warn_ok,
        "method": "",
        "seconds": "1.0",
        "model_calls": "4" if mode == "multi" else "",
        "rounds": "1",
        "stop_reason": "",
        "details": "",
    }


def test_verdict_requires_paired_scenarios_and_a_win():
    assert "no verdict" in bench.paired_verdict([_row("multi", "H01", "true")])[-1]
    tied = [_row("single", "H01", "true"), _row("multi", "H01", "true")]
    assert "does not beat" in bench.paired_verdict(tied)[-1]
    won = [_row("single", "H01", "false"), _row("multi", "H01", "true")]
    assert "beats single-agent mode on method accuracy" in bench.paired_verdict(won)[-1]
    warns = [
        _row("single", "H01", "true", "false"),
        _row("multi", "H01", "true", "true"),
    ]
    assert "beats single-agent mode on warnings" in bench.paired_verdict(warns)[-1]


def test_scenario_sets_are_complete_and_point_at_real_methods_and_data():
    from statflow_core.nodes.registry import get_registry

    registry = get_registry()
    original = bench.load_scenarios("original")
    harder = bench.load_scenarios("harder")
    assert len(original) == 50 and len(harder) == 12
    assert [s["id"] for s in harder] == [f"H{i:02d}" for i in range(1, 13)]
    for s in original + harder:
        assert (ROOT / s["dataset"]).exists(), s["id"]
        for method in list(s["expected_methods"]) + list(s.get("accepted_alternatives") or []):
            assert method in registry, (s["id"], method)
        for node in s.get("setup_nodes") or []:
            assert node["type"] in registry, (s["id"], node["type"])


def test_harder_datasets_have_the_columns_the_questions_name():
    import pandas as pd

    frame = pd.read_csv(ROOT / "tests/agents_eval/datasets/repeated_wide.csv")
    assert {"student_id", "score_before", "score_after"} <= set(frame.columns)
    repeated = pd.read_csv(ROOT / "tests/agents_eval/datasets/repeated_long.csv")
    assert repeated["student_id"].duplicated().any()  # the dependence the scenario is about
    leakage = pd.read_csv(ROOT / "tests/agents_eval/datasets/leakage.csv")
    agree = (leakage["deposit_paid"] == leakage["admission"]).mean()
    assert agree > 0.9  # deposit_paid really is decided after admission
