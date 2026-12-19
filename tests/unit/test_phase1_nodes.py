"""Every Phase 1 analysis node runs end-to-end through the executor on students.csv.

Checks that templates render with real values (StrictUndefined), previews are valid JSON, reports have the
three layers, and assumption checks / fixes are well formed.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from statflow_core.graph.model import Workflow

from ..conftest import STUDENTS, run_node, wf

CASES = [
    ("explore.data_dictionary", {}),
    ("explore.data_quality", {}),
    ("explore.frequencies", {"columns": ["track", "satisfaction"]}),
    ("explore.crosstab", {"row": "track", "column": "tutoring"}),
    ("stats.t_test_independent", {"outcome": "final_grade", "group": "tutoring"}),
    (
        "stats.t_test_independent",
        {"outcome": "final_grade", "group": "track", "first": "Day", "second": "Online"},
    ),
    ("stats.t_test_one_sample", {"column": "final_grade", "mu": 12}),
    ("stats.t_test_paired", {"first": "math_score", "second": "attendance"}),
    ("stats.anova_oneway", {"outcome": "final_grade", "group": "track"}),
    ("stats.kruskal_wallis", {"outcome": "study_hours", "group": "track"}),
    ("stats.mann_whitney", {"outcome": "study_hours", "group": "gender"}),
    ("stats.wilcoxon", {"first": "math_score", "second": "attendance"}),
    ("stats.chi_square", {"row": "track", "column": "satisfaction"}),
    ("stats.chi_square", {"row": "gender", "column": "tutoring"}),
    ("stats.correlation", {"columns": ["study_hours", "math_score", "final_grade"], "method": "spearman"}),
    ("stats.correlation", {"columns": ["math_score", "final_grade"]}),
    (
        "stats.linear_regression",
        {"outcome": "final_grade", "predictors": ["study_hours", "track", "tutoring"]},
    ),
    (
        "stats.logistic_regression",
        {"outcome": "tutoring", "event": "Yes", "predictors": ["math_score", "age"]},
    ),
    ("stats.power", {"test": "anova", "solve_for": "n", "effect": 0.25}),
    ("stats.power", {"test": "correlation", "solve_for": "effect", "n": 100}),
    ("stats.power", {"test": "chi_square", "solve_for": "power", "effect": 0.3, "n": 100, "df": 2}),
    ("viz.box_plot", {"column": "final_grade", "group": "track", "points": True}),
    ("viz.bar_chart", {"x": "track", "statistic": "mean", "y": "final_grade", "group": "tutoring"}),
    ("viz.bar_chart", {"x": "satisfaction", "statistic": "percent"}),
    ("viz.scatter_plot", {"x": "study_hours", "y": "math_score", "color": "gender"}),
]


@pytest.mark.parametrize(("node", "params"), CASES, ids=[f"{n}-{i}" for i, (n, _) in enumerate(CASES)])
def test_node_runs_through_executor(executor, node, params):
    nodes = [
        {"id": "read", "type": "io.read_csv", "params": {"path": str(STUDENTS)}},
        {"id": "n", "type": node, "params": params},
    ]
    edges = [] if node == "stats.power" else [("read", "table", "n", "table")]
    res = executor.run(Workflow.model_validate(wf(nodes if edges else nodes[1:], edges)))["n"]
    assert res.status == "done", res.error
    payload = json.loads(json.dumps(res.to_dict(), allow_nan=False))
    for preview in payload["outputs"].values():
        if preview["kind"] == "report":
            assert preview["answer"] and preview["technical"] is not None
            assert "{{" not in preview["answer"] + preview["explanation"] + preview["technical"]
            for check in preview["assumptions"]:
                assert check["status"] in {"green", "amber", "red", "grey"}
            for alt in preview["alternatives"]:
                assert alt["node"] and isinstance(alt["params"], dict)
    assert payload["info"].get("interpretation")


def test_quality_fixes_are_runnable(registry):
    df = pd.DataFrame(
        {
            "id": [1, 2, 2, 3, 4, 5, 6, 7, 8, 9],
            "v": ["1,5", "2", "2", "3", "4", "5", "6", "7", "8", "900"],
            "c": ["Male", "male ", "male ", "Female", "Female", "M", "F", "Male", "Female", "Female"],
            "empty": [np.nan] * 10,
            "x": [1, 2, 2, 3, 4, 5, 6, 7, 8, 500.0],
        }
    )
    out, _ = run_node("explore.data_quality", {"table": df})
    report = out["report"]
    checks = {c.id for c in report.checks}
    assert {
        "duplicates",
        "numbers_as_text",
        "inconsistent_labels",
        "useless_column",
        "missing",
        "extreme_values",
    } <= checks
    assert report.values["score"] < 90
    for fix in report.alternatives:  # every suggested fix must run on the data it was suggested for
        m = registry.get(fix["node"])
        run_node(fix["node"], {"table": df}, fix["params"])
        assert m.id == fix["node"]


def test_reports_explain_wrong_inputs():
    from statflow_core.nodes.types import NodeError

    df = pd.read_csv(STUDENTS)
    with pytest.raises(NodeError) as e:
        run_node("stats.t_test_independent", {"table": df}, {"outcome": "final_grade", "group": "track"})
    assert "ANOVA" in e.value.fix
    with pytest.raises(NodeError) as e:
        run_node("stats.t_test_independent", {"table": df}, {"outcome": "gender", "group": "tutoring"})
    assert e.value.code == "not_numeric"
    with pytest.raises(NodeError) as e:
        run_node("stats.logistic_regression", {"table": df}, {"outcome": "track", "predictors": ["age"]})
    assert e.value.code == "not_binary"


def test_alternative_suggested_when_normality_fails():
    rng = np.random.default_rng(1)
    df = pd.DataFrame(
        {"y": np.concatenate([rng.exponential(1, 12), rng.exponential(3, 12)]), "g": ["a"] * 12 + ["b"] * 12}
    )
    out, _ = run_node("stats.t_test_independent", {"table": df}, {"outcome": "y", "group": "g"})
    r = out["report"]
    if any(c.status == "red" for c in r.checks if c.id == "normality"):
        assert r.alternatives[0]["node"] == "stats.mann_whitney"


def test_missing_value_warnings_name_the_users_columns():
    df = pd.read_csv(STUDENTS)
    _, ctx = run_node(
        "stats.t_test_independent", {"table": df}, {"outcome": "final_grade", "group": "tutoring"}
    )
    assert any("final_grade, tutoring" in w for w in ctx.warnings), ctx.warnings
    _, ctx = run_node("viz.box_plot", {"table": df}, {"column": "final_grade", "group": "track"})
    assert any("final_grade, track" in w for w in ctx.warnings), ctx.warnings


def _quality_impl():
    import importlib.util

    from statflow_core.nodes.registry import get_registry

    path = get_registry().get("explore.data_quality").directory / "impl.py"
    spec = importlib.util.spec_from_file_location("dq_impl", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize(
    "frame",
    [
        {"a": [0.0, -0.0, 1.0]},
        {"a": [float("nan"), float("nan"), 1.0], "b": ["x", "x", None]},
        {"a": pd.Series([None, float("nan"), "q"], dtype=object)},
        {"a": pd.Series([1, 1.0, "1"], dtype=object)},
        {"a": pd.Series([True, 1, 0], dtype=object)},
        {"a": [[1], [1], [2]]},
        {"a": pd.Categorical(["x", "x", "y"])},
        {"a": pd.to_datetime(["2020-01-01", "2020-01-01", None])},
    ],
)
def test_fast_duplicate_count_matches_pandas(frame):
    df = pd.DataFrame(frame)
    assert _quality_impl()._count_duplicates(df) == int(df.duplicated().sum())


def test_fast_duplicate_and_constant_checks_on_random_data():
    import numpy as np

    mod = _quality_impl()
    rng = np.random.default_rng(1)
    df = pd.DataFrame(
        {
            "a": rng.integers(0, 3, 5000),
            "b": rng.choice(["u", "v", None], 5000),
            "c": rng.integers(0, 2, 5000).astype(float),
            "k": ["same"] * 5000,
        }
    )
    assert mod._count_duplicates(df) == int(df.duplicated().sum())
    for col in df.columns:
        assert mod._constant(df[col]) == (df[col].nunique(dropna=True) == 1)
    assert not mod._constant(pd.Series([None, None])) and mod._constant(pd.Series([2.0, None, 2.0]))
