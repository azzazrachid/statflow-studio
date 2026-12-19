"""Academy: every mission can be solved by a real workflow, and a bare starter solves nothing (ADR 0019)."""

from __future__ import annotations

from typing import Any

import pytest

from statflow_core.academy import CONCEPTS, evaluate, localise, mission, missions
from statflow_core.graph import Executor, Workflow

READ = {
    "sample://students.csv": "io.read_csv",
    "sample://churn.csv": "io.read_csv",
    "sample://survey.csv": "survey.read_survey",
}
REV = ("rev", "survey.reverse_items", {"items": ["sat3"], "mode": "replace"}, "read")
TT = ("tt", "stats.t_test_independent", {"outcome": "final_grade", "group": "tutoring"}, "read")

# (id, type, params, source) — source "read" is the mission's data node
SOLUTIONS: dict[str, list[tuple[str, str, dict[str, Any], str]]] = {
    "first_look": [("d", "explore.describe", {"columns": ["final_grade"]}, "read")],
    "categories": [
        ("f", "explore.frequencies", {"columns": ["track"]}, "read"),
        ("b", "viz.bar_chart", {"x": "track"}, "read"),
    ],
    "quality": [("m", "prep.missing_values", {}, "read"), ("q", "explore.data_quality", {}, "m")],
    "histogram": [("h", "viz.histogram", {"column": "study_hours"}, "read")],
    "boxplot": [("b", "viz.box_plot", {"column": "final_grade", "group": "track"}, "read")],
    "means_ci": [
        (
            "b",
            "viz.bar_chart",
            {"x": "track", "statistic": "mean", "y": "final_grade", "error_bars": True},
            "read",
        )
    ],
    "first_ttest": [TT, ("b", "viz.box_plot", {"column": "final_grade", "group": "tutoring"}, "read")],
    "three_groups": [("a", "stats.anova_oneway", {"outcome": "final_grade", "group": "track"}, "read")],
    "robust": [("k", "stats.kruskal_wallis", {"outcome": "study_hours", "group": "track"}, "read")],
    "many_tests": [
        TT,
        ("t2", "stats.t_test_independent", {"outcome": "study_hours", "group": "tutoring"}, "read"),
        ("adj", "stats.adjust_p", {}, "tt|t2"),
    ],
    "crosstab": [("x", "explore.crosstab", {"row": "track", "column": "tutoring"}, "read")],
    "chi_square": [("c", "stats.chi_square", {"row": "track", "column": "tutoring"}, "read")],
    "correlation": [
        ("c", "stats.correlation", {"columns": ["study_hours", "final_grade"]}, "read"),
        ("s", "viz.scatter_plot", {"x": "study_hours", "y": "final_grade"}, "read"),
    ],
    "simple_regression": [
        ("r", "stats.linear_regression", {"outcome": "final_grade", "predictors": ["study_hours"]}, "read")
    ],
    "multiple_regression": [
        (
            "r",
            "stats.linear_regression",
            {
                "outcome": "final_grade",
                "predictors": ["study_hours", "math_score", "track"],
                "categorical": ["track"],
            },
            "read",
        )
    ],
    "logistic": [
        (
            "g",
            "stats.logistic_regression",
            {"outcome": "churned", "event": "Yes", "predictors": ["tenure_months", "support_calls"]},
            "read",
        )
    ],
    "reverse_item": [REV],
    "alpha": [REV, ("rel", "survey.reliability", {"items": ["sat1", "sat2", "sat3", "sat4"]}, "rev")],
    "clean_then_analyse": [
        ("f", "prep.filter", {"condition": "attendance >= 50"}, "read"),
        ("c", "prep.compute", {"name": "ratio", "formula": "final_grade / 20"}, "f"),
        ("d", "explore.describe", {"columns": ["ratio"]}, "c"),
    ],
    "share_code": [TT],
}


def build(m: dict[str, Any], steps: list[tuple[str, str, dict[str, Any], str]], registry) -> dict[str, Any]:
    nodes = [{"id": "read", "type": READ[m["dataset"]], "params": {"path": m["dataset"]}}]
    edges = []
    for nid, typ, params, src in steps:
        nodes.append({"id": nid, "type": typ, "params": params})
        man = registry.get(typ)
        for i, s in enumerate(src.split("|")):
            port = [p["id"] for p in man.inputs][i]
            out = [p["id"] for p in registry.get(next(n["type"] for n in nodes if n["id"] == s)).outputs]
            sport = "report" if "report" in out and port.startswith("report") else out[0]
            edges.append({"source": s, "source_port": sport, "target": nid, "target_port": port})
    return {"nodes": nodes, "edges": edges}


def run(executor: Executor, wf: dict[str, Any]) -> dict[str, Any]:
    return executor.run(Workflow.model_validate(wf))


def test_twenty_missions_cover_every_concept():
    ms = missions()
    assert len(ms) == 20 and len({m["id"] for m in ms}) == 20
    assert {m["concept"] for m in ms} == set(CONCEPTS)
    assert set(SOLUTIONS) == {m["id"] for m in ms}
    for m in ms:
        for lang in ("en", "fr", "ar"):
            loc = localise(m, lang)
            assert loc["title"] and loc["story"] and loc["takeaway"] and all(s["text"] for s in loc["steps"])
            assert loc["title"] == m["title"][lang]


@pytest.mark.parametrize("mission_id", sorted(SOLUTIONS))
def test_each_mission_is_solved_only_by_doing(mission_id, executor):
    m = mission(mission_id)
    starter = build(m, [], executor.registry)
    assert not any(evaluate(m, starter, run(executor, starter))), "a bare starter must not complete any step"
    wf = build(m, SOLUTIONS[mission_id], executor.registry)
    results = run(executor, wf)
    errors = {k: r.error for k, r in results.items() if r.status == "error"}
    assert not errors
    status = evaluate(m, wf, results)
    assert all(
        s is True or (s is None and step["check"]["kind"] == "event")
        for s, step in zip(status, m["steps"], strict=True)
    ), status


def test_failed_node_does_not_count(executor):
    m = mission("first_ttest")
    wf = build(
        m,
        [("tt", "stats.t_test_independent", {"outcome": "final_grade", "group": "track"}, "read")],
        executor.registry,
    )
    wf["nodes"][1]["params"]["group"] = "tutoring"
    wf["nodes"][1]["params"]["outcome"] = "no_such_column"
    assert evaluate(m, wf, run(executor, wf))[0] is False


def test_academy_api():
    from fastapi.testclient import TestClient

    from statflow_core.api.app import create_app

    c = TestClient(create_app())
    fr = c.get("/api/academy/missions", params={"language": "fr"}).json()
    assert len(fr) == 20 and fr[6]["title"].startswith("La différence")
    wf = {
        "nodes": [
            {"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
            {
                "id": "tt",
                "type": "stats.t_test_independent",
                "params": {"outcome": "final_grade", "group": "tutoring"},
            },
        ],
        "edges": [{"source": "read", "source_port": "table", "target": "tt", "target_port": "table"}],
    }
    res = c.post("/api/academy/check", json={"mission_id": "first_ttest", "workflow": wf}).json()
    assert res["steps"] == [True, False]
    assert c.post("/api/academy/check", json={"mission_id": "nope", "workflow": wf}).status_code == 404
