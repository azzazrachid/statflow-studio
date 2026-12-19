"""Code export: generated Python runs and reproduces StatFlow's numbers; R too when Rscript is available."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from statflow_core.codegen import export, file_name
from statflow_core.codegen.expr import to_python, to_r
from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.nodes.registry import get_registry

from ..conftest import wf

RSCRIPT = shutil.which("Rscript") or next(
    (
        str(p)
        for p in Path(os.environ.get("LOCALAPPDATA", "/nonexistent"), "Programs", "R").glob(
            "R-*/bin/Rscript.exe"
        )
    ),
    None,
)

STUDENTS = wf(
    [
        {"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
        {"id": "clean", "type": "prep.clean_text", "params": {"case": "keep"}},
        {"id": "codes", "type": "prep.missing_values", "params": {"codes": "-99", "strategy": "keep"}},
        {
            "id": "adult",
            "type": "prep.filter",
            "params": {"condition": "age >= 19 and not is_missing(final_grade)"},
        },
        {
            "id": "calc",
            "type": "prep.compute",
            "params": {"name": "score", "formula": "row_mean(math_score, final_grade * 5)"},
        },
        {
            "id": "rec",
            "type": "prep.recode",
            "params": {"column": "age", "rules": "18:21 = young; else = older", "new_name": "age_group"},
        },
        {
            "id": "sel",
            "type": "prep.select_columns",
            "params": {"drop": ["student_id"], "rename": "on_campus = campus"},
        },
        {"id": "srt", "type": "prep.sort", "params": {"by": ["age"], "descending": True}},
        {"id": "out", "type": "prep.outliers", "params": {"columns": ["study_hours"], "action": "flag"}},
        {
            "id": "conv",
            "type": "prep.convert_types",
            "params": {"columns": ["satisfaction"], "to": "ordered", "order": "Low, Medium, High"},
        },
        {"id": "desc", "type": "explore.describe", "params": {"columns": ["final_grade", "math_score"]}},
        {
            "id": "desc2",
            "type": "explore.describe",
            "params": {"columns": ["final_grade"], "show_ci": True, "confidence": 0.9, "decimals": "2"},
        },
        {
            "id": "read2",
            "type": "io.read_csv",
            "params": {"path": "sample://students.csv", "missing_codes": "-99, 999", "skip_rows": 0},
        },
        {"id": "freq", "type": "explore.frequencies", "params": {"columns": ["track"]}},
        {"id": "xt", "type": "explore.crosstab", "params": {"row": "track", "column": "tutoring"}},
        {"id": "dd", "type": "explore.data_dictionary"},
        {"id": "dq", "type": "explore.data_quality"},
        {
            "id": "tt",
            "type": "stats.t_test_independent",
            "params": {"outcome": "final_grade", "group": "tutoring"},
        },
        {"id": "mw", "type": "stats.mann_whitney", "params": {"outcome": "final_grade", "group": "tutoring"}},
        {"id": "an", "type": "stats.anova_oneway", "params": {"outcome": "final_grade", "group": "track"}},
        {"id": "kw", "type": "stats.kruskal_wallis", "params": {"outcome": "final_grade", "group": "track"}},
        {"id": "chi", "type": "stats.chi_square", "params": {"row": "track", "column": "tutoring"}},
        {"id": "cor", "type": "stats.correlation", "params": {"columns": ["math_score", "final_grade"]}},
        {"id": "one", "type": "stats.t_test_one_sample", "params": {"column": "final_grade", "mu": 12}},
        {
            "id": "pair",
            "type": "stats.t_test_paired",
            "params": {"first": "math_score", "second": "attendance"},
        },
        {"id": "wil", "type": "stats.wilcoxon", "params": {"first": "math_score", "second": "attendance"}},
        {
            "id": "lm",
            "type": "stats.linear_regression",
            "params": {"outcome": "final_grade", "predictors": ["study_hours", "track"]},
        },
        {
            "id": "glm",
            "type": "stats.logistic_regression",
            "params": {"outcome": "tutoring", "predictors": ["math_score"]},
        },
        {
            "id": "pred",
            "type": "stats.logistic_regression",
            "params": {
                "outcome": "tutoring",
                "predictors": ["math_score", "study_hours", "track"],
                "mode": "predict",
            },
        },
        {
            "id": "pred2",
            "type": "stats.logistic_regression",
            "params": {
                "outcome": "tutoring",
                "predictors": ["math_score", "attendance"],
                "mode": "predict",
                "validation": "cv",
                "folds": 4,
                "penalty": "l1",
                "solver": "saga",
                "threshold_rule": "youden",
                "missing": "impute",
            },
        },
        {"id": "adj", "type": "stats.adjust_p", "params": {"method": "holm"}},
        {"id": "pw", "type": "stats.power", "params": {"test": "t_two", "solve_for": "n", "effect": 0.5}},
        {"id": "hist", "type": "viz.histogram", "params": {"column": "final_grade"}},
        {
            "id": "hist2",
            "type": "viz.histogram",
            "params": {"column": "study_hours", "bins_rule": "count", "bins": 8, "fill_color": "#E69F00"},
        },
        {
            "id": "hist3",
            "type": "viz.histogram",
            "params": {
                "column": "math_score",
                "bins_rule": "width",
                "bin_width": 5,
                "title": "Maths : notes",
            },
        },
        {"id": "hist4", "type": "viz.histogram", "params": {"column": "age", "bins": 0}},  # v1 parameters
        {"id": "box", "type": "viz.box_plot", "params": {"column": "final_grade", "group": "track"}},
        {
            "id": "bar",
            "type": "viz.bar_chart",
            "params": {"x": "track", "statistic": "mean", "y": "final_grade"},
        },
        {"id": "sc", "type": "viz.scatter_plot", "params": {"x": "math_score", "y": "final_grade"}},
    ],
    [
        ("read", "table", "clean", "table"),
        ("clean", "table", "codes", "table"),
        ("codes", "table", "adult", "table"),
        ("adult", "table", "calc", "table"),
        ("calc", "table", "rec", "table"),
        ("rec", "table", "sel", "table"),
        ("sel", "table", "srt", "table"),
        ("srt", "table", "out", "table"),
        ("out", "table", "conv", "table"),
        *[
            ("read", "table", n, "table")
            for n in (
                "desc",
                "desc2",
                "freq",
                "xt",
                "dd",
                "dq",
                "tt",
                "mw",
                "an",
                "kw",
                "chi",
                "cor",
                "one",
                "pair",
                "wil",
                "lm",
                "glm",
                "pred",
                "pred2",
                "hist",
                "hist2",
                "hist3",
                "hist4",
                "box",
                "bar",
                "sc",
            )
        ],
        ("tt", "report", "adj", "test_1"),
        ("an", "report", "adj", "test_2"),
        ("chi", "report", "adj", "test_3"),
    ],
)


def _run(path: Path, *cmd: str) -> str:
    env = {**os.environ, "MPLBACKEND": "Agg", "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.run(
        [*cmd, str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=300,
        cwd=path.parent,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    return proc.stdout


@pytest.fixture(scope="module")
def results():
    return Executor(get_registry(), OutputCache()).run(Workflow.model_validate(STUDENTS))


def test_python_export_runs_and_reproduces_statflow(tmp_path, results):
    script = tmp_path / "analyse é.py"
    script.write_text(export(STUDENTS, "python", title="Students"), encoding="utf-8")
    out = _run(script, sys.executable)
    v = {k: r.outputs["report"].values for k, r in results.items() if "report" in (r.outputs or {})}
    assert f"= {v['tt']['statistic']:.4f}, p" in out
    assert f"t({v['tt']['df']:.2f})" in out
    assert f"Chi-square({int(v['chi']['df'])}) = {v['chi']['statistic']:.4f}" in out
    assert f"r = {v['cor']['r']:.4f}" in out
    assert f"H(2) = {v['kw']['statistic']:.4f}" in out
    assert f"t({v['one']['n'] - 1}) = {v['one']['statistic']:.4f}" in out
    assert f"t({v['pair']['n'] - 1}) = {v['pair']['statistic']:.4f}" in out
    prep = results["conv"].outputs["table"]
    assert f"{len(prep)} of " in out  # the filter kept as many rows as StatFlow
    # Predict mode: the exported scikit-learn pipeline gives StatFlow's test-set numbers
    for key in ("pred", "pred2"):
        for metric in ("auc", "balanced_accuracy", "brier"):
            assert f"{metric} = {v[key][metric]:.4f}" in out, (key, metric)


def test_r_and_quarto_exports_are_complete(results):
    r = export(STUDENTS, "r", title="Students")
    assert "t.test(final_grade ~ tutoring" in r and ".p <- c(t_test_independent_" in r
    assert "no R code" not in r
    q = export(STUDENTS, "quarto", title="Étudiants")
    assert q.startswith('---\ntitle: "Étudiants"') and q.count("```{python}") == 1 + len(STUDENTS["nodes"])
    assert "engine: knitr" in export(STUDENTS, "quarto", quarto_engine="r")
    assert file_name("Mon analyse (v2)", "r") == "Mon_analyse_v2.R"


@pytest.mark.skipif(RSCRIPT is None, reason="R is not installed")
def test_r_export_runs_and_reproduces_statflow(tmp_path, results):
    base = [n for n in STUDENTS["nodes"] if n["type"] != "stats.power"]  # pwr package not required
    w = {**STUDENTS, "nodes": base}
    script = tmp_path / "analyse é.R"
    script.write_text(export(w, "r"), encoding="utf-8")
    out = _run(script, RSCRIPT)  # type: ignore[arg-type]
    v = results["tt"].outputs["report"].values
    assert (
        re.search(rf"t = {v['statistic']:.4f}".replace("-", "-?"), out) or f"{v['statistic']:.3f}"[:6] in out
    )


def test_survey_export_matches_reliability(tmp_path):
    w = wf(
        [
            {"id": "read", "type": "io.read_csv", "params": {"path": "sample://survey.csv"}},
            {
                "id": "rev",
                "type": "survey.reverse_items",
                "params": {"items": ["sat3"], "scale_min": 1, "scale_max": 5},
            },
            {
                "id": "score",
                "type": "survey.scale_score",
                "params": {"items": ["sat1", "sat2", "sat3_r", "sat4"], "name": "satisfaction"},
            },
            {
                "id": "rel",
                "type": "survey.reliability",
                "params": {"items": ["sat1", "sat2", "sat3_r", "sat4"]},
            },
        ],
        [
            ("read", "table", "rev", "table"),
            ("rev", "table", "score", "table"),
            ("rev", "table", "rel", "table"),
        ],
    )
    res = Executor(get_registry(), OutputCache()).run(Workflow.model_validate(w))
    script = tmp_path / "survey.py"
    script.write_text(export(w, "python"), encoding="utf-8")
    out = _run(script, sys.executable)
    assert f"Cronbach's alpha = {res['rel'].outputs['report'].values['alpha']:.3f}" in out


@pytest.mark.parametrize(
    ("expr", "py", "r"),
    [
        (
            "age >= 18 and track == 'Day'",
            '((d["age"] >= 18) & (d["track"] == "Day"))',
            '((d[["age"]] >= 18) & (d[["track"]] == "Day"))',
        ),
        (
            "track in ['Day', 'Online']",
            'd["track"].isin(["Day", "Online"])',
            '(d[["track"]] %in% c("Day", "Online"))',
        ),
        (
            "if_else(`study hours` > 10, 1, 0)",
            'pd.Series(np.where((d["study hours"] > 10), 1, 0), index=d.index)',
            'ifelse((d[["study hours"]] > 10), 1, 0)',
        ),
        ("not is_missing(x)", '(~d["x"].isna())', '(!is.na(d[["x"]]))'),
    ],
)
def test_expression_translation(expr, py, r):
    assert to_python(expr, "d") == py
    assert to_r(expr, "d") == r
