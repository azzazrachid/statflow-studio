"""Dashboard Builder: KPI tiles quote executed nodes; misleading charts are flagged."""

from __future__ import annotations

import copy

from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.graph import Workflow
from statflow_core.story.dashboard import build_dashboard, chart_n, chart_warnings

STEPS = {
    "d": ("explore.describe", {"columns": ["final_grade"]}),
    "tt": ("stats.t_test_independent", {"outcome": "final_grade", "group": "tutoring"}),
    "b": ("viz.bar_chart", {"x": "track", "statistic": "mean", "y": "final_grade", "error_bars": True}),
    "h": ("viz.histogram", {"column": "study_hours"}),
}


def workflow() -> dict:
    nodes = [{"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}]
    nodes += [{"id": k, "type": t, "params": p} for k, (t, p) in STEPS.items()]
    edges = [{"source": "r", "source_port": "table", "target": k, "target_port": "table"} for k in STEPS]
    return {"nodes": nodes, "edges": edges}


def ids(warnings):
    return [w["id"] for w in warnings]


def test_kpis_and_charts_come_from_executed_nodes(executor):
    wf = Workflow.model_validate(workflow())
    results = executor.run(wf)
    d = build_dashboard(wf, results)
    kpis = {k["id"]: k for k in d["kpis"]}
    assert kpis["r:rows"]["value"] == "300"
    mean = results["d"].outputs["table"].set_index("variable").loc["final_grade", "mean"]
    assert kpis["d:mean.final_grade"]["value"] == f"{mean:.2f}"
    assert kpis["d:mean.final_grade"]["note"] == "n = 294"
    assert "tt:cohen_d" in kpis
    charts = {c["id"]: c for c in d["charts"]}
    assert charts["b"]["n"] == 294 and charts["b"]["warnings"] == []  # bars start at zero, n known
    assert charts["h"]["n"] == 300  # study_hours has no missing values
    assert kpis["tt:cohen_d"]["note"] == "n = 294"


def test_warnings_for_misleading_charts():
    bar = {
        "mark": "bar",
        "data": {"values": [{"x": "a", "n": 3, "v": 10}, {"x": "b", "n": 4, "v": 11}]},
        "encoding": {"x": {"field": "x", "type": "nominal"}, "y": {"field": "v", "type": "quantitative"}},
    }
    assert chart_warnings(bar) == [] and chart_n(bar) == 7
    trunc = copy.deepcopy(bar)
    trunc["encoding"]["y"]["scale"] = {"zero": False}
    assert ids(chart_warnings(trunc)) == ["truncated_axis"]
    trunc["encoding"]["y"]["scale"] = {"domain": [9, 12]}
    assert ids(chart_warnings(trunc)) == ["truncated_axis"]
    line = copy.deepcopy(trunc)
    line["mark"] = "line"  # a line need not start at zero
    assert chart_warnings(line) == []
    pie = {
        "mark": {"type": "arc"},
        "data": {"values": [{"c": str(i), "n": 1} for i in range(8)]},
        "encoding": {"theta": {"field": "n", "type": "quantitative"}, "color": {"field": "c"}},
    }
    assert ids(chart_warnings(pie)) == ["pie_many"]
    dual = {"layer": [bar, bar], "resolve": {"scale": {"y": "independent"}}, "data": bar["data"]}
    assert "dual_axis" in ids(chart_warnings(dual))
    flat3d = {**bar, "description": "3D bar chart"}
    assert ids(chart_warnings(flat3d)) == ["three_d"]
    percent = {**bar, "data": {"values": [{"x": "a", "v": 40.0}, {"x": "b", "v": 60.0}]}}
    assert ids(chart_warnings(percent)) == ["missing_n"]  # aggregated rows are not cases
    assert chart_n({**percent, "usermeta": {"statflow": {"n": 2000}}}) == 2000
    no_n = {**bar, "data": {"url": "data.csv"}}
    assert ids(chart_warnings(no_n, "fr")) == ["missing_n"]
    assert "nombre de cas" in chart_warnings(no_n, "fr")[0]["message"]


def test_story_and_dashboard_api():
    c = TestClient(create_app())
    wf = workflow()
    s = c.post("/api/story", json={"workflow": wf, "audience": "executive", "language": "fr"}).json()
    assert s["audience"] == "executive" and s["main"] in {"tt"} and s["sections"][2]["sentences"][0]["node"]
    page = c.post(
        "/api/story", json={"workflow": wf, "format": "html", "footer": False, "title": "Tutorat été"}
    ).json()
    assert page["filename"] == "Tutorat_été.html" and "statflow-footer" not in page["content"]
    d = c.post("/api/dashboard", json={"workflow": wf}).json()
    assert {"kpis", "charts"} <= set(d)
    h = c.post(
        "/api/dashboard",
        json={"workflow": wf, "format": "html", "kpis": ["r:rows"], "charts": ["b"], "images": {"b": "AAA="}},
    ).json()
    assert (
        "Records" in h["content"] and "base64,AAA=" in h["content"] and "Mean final_grade" not in h["content"]
    )


def test_warnings_endpoint():
    c = TestClient(create_app())
    spec = {
        "mark": "bar",
        "data": {"values": [{"x": "a", "n": 3, "v": 10}]},
        "encoding": {"y": {"field": "v", "type": "quantitative", "scale": {"zero": False}}},
    }
    assert [w["id"] for w in c.post("/api/dashboard/warnings", json={"spec": spec}).json()] == [
        "truncated_axis"
    ]


def test_story_html_written_to_path(tmp_path):
    c = TestClient(create_app())
    target = tmp_path / "قصة été" / "story.html"
    target.parent.mkdir()
    res = c.post("/api/story", json={"workflow": workflow(), "format": "html", "path": str(target)}).json()
    assert res["path"] == str(target) and "<h1>" in target.read_text(encoding="utf-8")
