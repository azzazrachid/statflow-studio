"""The parameter validation engine and column propagation (ADR 0025)."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.graph.propagation import input_columns
from statflow_core.nodes.registry import get_registry
from statflow_core.nodes.types import NodeError
from statflow_core.nodes.validation import ColumnInfo, columns_of, effective_level, validate_params

REG = get_registry()


def _codes(issues):
    return sorted((i.param, i.code) for i in issues)


def test_collects_every_problem_at_once():
    m = REG.get("viz.histogram")
    issues = validate_params(m, {"bins": "many", "colour": "red"})
    assert _codes(issues) == [("bins", "type"), ("colour", "unknown")]
    m = REG.get("stats.t_test_independent")
    issues = validate_params(m, {"confidence": 2, "alternative": "sideways"})
    codes = _codes(issues)
    assert ("alternative", "option") in codes and ("outcome", "required") in codes
    assert any(c[1] in ("maximum", "option") and c[0] == "confidence" for c in codes)


def test_columns_are_checked_against_the_data():
    m = REG.get("stats.t_test_independent")
    df = pd.DataFrame({"score": [1.0, 2.0, 3.0], "group": ["a", "b", "a"], "code": [1, 2, 1]})
    cols = {"table": columns_of(df)}
    assert validate_params(m, {"outcome": "score", "group": "group"}, cols) == []
    assert validate_params(m, {"outcome": "score", "group": "code"}, cols) == []  # numeric code, few values
    issues = validate_params(m, {"outcome": "group", "group": "nope"}, cols)
    assert _codes(issues) == [("group", "column_missing"), ("outcome", "column_kind")]
    assert "'nope'" in issues[0].message or "'nope'" in issues[1].message


def test_hidden_parameters_and_constraints(monkeypatch):
    m = REG.get("viz.histogram")
    data = dict(m.data)
    data["constraints"] = [
        {"when": {"bins": [0]}, "require": {"column": ["x"]}, "message": "Auto bins need x."}
    ]
    monkeypatch.setattr(m, "data", data)
    issues = validate_params(m, {"bins": 0, "column": "y"})
    assert [(i.param, i.code, i.message) for i in issues] == [("column", "constraint", "Auto bins need x.")]
    assert validate_params(m, {"bins": 5, "column": "y"}) == []


def test_levels_v1_values_are_mapped():
    assert effective_level({"level": "beginner"}) == "essential"
    assert effective_level({}) == "standard"
    assert effective_level({"level": "expert"}) == "expert"


def test_executor_reports_a_wrong_column_before_running():
    wf = Workflow.model_validate(
        {
            "nodes": [
                {"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
                {"id": "h", "type": "viz.histogram", "params": {"column": "gender"}},
            ],
            "edges": [{"source": "r", "source_port": "table", "target": "h", "target_port": "table"}],
        }
    )
    res = Executor(REG, OutputCache()).run(wf)["h"]
    assert res.status == "error" and res.error["code"] == "invalid_parameter"
    assert "gender" in res.error["message"] and "numeric" in res.error["message"]
    with pytest.raises(NodeError) as exc:
        REG.get("viz.histogram").resolve_params({"bins_rule": "count", "bins": -1})
    assert exc.value.code == "invalid_parameter"


def _wf(path):
    return Workflow.model_validate(
        {
            "nodes": [
                {"id": "r", "type": "io.read_csv", "params": {"path": str(path)}},
                {"id": "f", "type": "prep.filter", "params": {"condition": "age > 1"}},
                {"id": "s", "type": "prep.select_columns", "params": {"keep": ["age", "groupe"]}},
                {
                    "id": "t",
                    "type": "stats.t_test_independent",
                    "params": {"outcome": "age", "group": "groupe"},
                },
            ],
            "edges": [
                {"source": "r", "source_port": "table", "target": "f", "target_port": "table"},
                {"source": "f", "source_port": "table", "target": "s", "target_port": "table"},
                {"source": "s", "source_port": "table", "target": "t", "target_port": "table"},
            ],
        }
    )


def test_propagation_without_running_the_analysis(odd_dir, monkeypatch):
    path = odd_dir / "données.csv"
    pd.DataFrame({"age": [20, 30, 40, 50], "groupe": ["a", "b", "a", "b"], "x": [1, 2, 3, 4]}).to_csv(
        path, index=False
    )
    ex = Executor(REG, OutputCache())
    ran = []
    real = ex.run

    def spy(wf, targets=None, **kw):
        ran.append(tuple(targets or ()))
        return real(wf, targets, **kw)

    monkeypatch.setattr(ex, "run", spy)
    cols = input_columns(ex, _wf(path), "t")["table"]
    assert [c["name"] for c in cols] == ["age", "groupe"]
    assert ran == [("r",)]  # only the reader ran; filter and select used their rules; the t-test never ran


def test_validate_and_columns_endpoints(odd_dir):
    path = odd_dir / "données.csv"
    pd.DataFrame({"age": [20, 30, 40, 50], "groupe": ["a", "b", "a", "b"]}).to_csv(path, index=False)
    body = _wf(path).model_dump()
    c = TestClient(create_app(token=""))
    ok = c.post("/api/nodes/validate", json={"workflow": body, "node_id": "t"}).json()
    assert ok["issues"] == [] and [x["name"] for x in ok["ports"]["table"]] == ["age", "groupe"]
    bad = c.post(
        "/api/nodes/validate", json={"workflow": body, "node_id": "t", "params": {"outcome": "groupe"}}
    ).json()
    assert {(i["param"], i["code"]) for i in bad["issues"]} == {
        ("outcome", "column_kind"),
        ("group", "required"),
    }
    cols = c.post("/api/workflow/columns", json={"workflow": body, "node_id": "s"}).json()
    assert [x["name"] for x in cols["ports"]["table"]] == ["age", "groupe"]
    assert c.post("/api/nodes/validate", json={"workflow": body, "node_id": "zz"}).status_code == 404
    nodes = c.get("/api/nodes").json()
    levels = {p["level"] for n in nodes for p in n.get("parameters", [])}
    assert levels <= {"essential", "standard", "advanced", "expert"}
    assert ColumnInfo("a", "numeric").n_unique == 0


def test_units_and_decimal_commas():
    m = REG.get("stats.t_test_independent")
    assert m.resolve_params({"outcome": "a", "group": "b", "confidence": "90%"})["confidence"] == 0.9
    assert m.resolve_params({"outcome": "a", "group": "b", "confidence": "0,9"})["confidence"] == 0.9
    issues = validate_params(m, {"outcome": "a", "group": "b", "confidence": "95"})
    assert [(i.param, i.code) for i in issues] == [("confidence", "maximum")]


def test_guide_tools_report_every_problem_with_data_columns():
    from statflow_core.guide.tools import GuideSession

    wf = {
        "nodes": [{"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}],
        "edges": [],
    }
    ex = Executor(REG, OutputCache())
    s = GuideSession(REG, ex, wf, auto_approve=True)
    bad = s.call(
        "add_node", {"type": "stats.t_test_independent", "params": {"outcome": "gender", "group": "nope"}}
    )
    assert "error" in bad, bad
    assert "'gender' is categorical" in bad["error"] and "no column 'nope'" in bad["error"]
    good = {"outcome": "final_grade", "group": "tutoring"}
    ok = s.call("add_node", {"type": "stats.t_test_independent", "params": good})
    assert "error" not in ok, ok
    res = s.call("set_parameters", {"node_id": ok["node_id"], "params": {"confidence": 3}})
    assert "at most 0.999" in res["error"]
