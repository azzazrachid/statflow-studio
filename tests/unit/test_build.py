"""Workflow builder (Stage 7): a research goal becomes one validated change set, never applied silently."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.graph import Executor, OutputCache
from statflow_core.guide.build import design
from statflow_core.guide.tools import GuideSession, ToolError
from statflow_core.nodes.registry import get_registry

WF = {
    "nodes": [{"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}],
    "edges": [],
}


def session() -> GuideSession:
    reg = get_registry()
    return GuideSession(reg, Executor(reg, OutputCache()), WF, "read")


def test_a_goal_becomes_a_valid_change_set_that_is_not_applied():
    s = session()
    before = [n["id"] for n in s.workflow["nodes"]]
    r = design(s, "Do students with tutoring get better final grades?")
    cs = r["change_set"]
    assert cs["valid"] and cs["impact"] == "structural" and "workflow" not in cs
    added = [c["node"]["type"] for c in cs["changes"] if c.get("op") == "add_node"]
    assert added == ["stats.t_test_independent"]
    assert cs["changes"][0]["node"]["inputs"][0]["source"] == "read"
    assert [n["id"] for n in s.workflow["nodes"]] == before  # nothing applied
    assert r["nodes"] == ["Compare two groups (t-test)"]


def test_a_model_with_a_check_node_gets_both():
    r = design(session(), "What predicts whether a student takes tutoring? Use age and study hours.")
    types = [c["node"]["type"] for c in r["change_set"]["changes"] if c.get("op") == "add_node"]
    assert types == ["stats.logistic_regression", "stats.logistic_checks"]
    check = r["change_set"]["changes"][1]["node"]
    assert check["params"] == {"outcome": "tutoring", "predictors": ["age", "study_hours"]}


def test_a_vague_question_is_refused_with_what_is_missing():
    with pytest.raises(ToolError, match="could not find a method"):
        design(session(), "help me")
    with pytest.raises(ToolError):
        design(session(), "Is logistic regression appropriate?")


def test_build_endpoint_returns_the_change_set_and_saves_nothing():
    c = TestClient(create_app(token=""))
    out = c.post(
        "/api/guide/build",
        json={"workflow": WF, "question": "Do students with tutoring get better final grades?"},
    ).json()
    assert out["change_set"]["valid"] and out["method"] == "welch_t"
    assert c.post("/api/guide/build", json={"workflow": WF, "question": "help me"}).status_code == 422


def test_build_answers_in_french():
    r = design(session(), "Les étudiants qui suivent du tutorat ont-ils de meilleures notes finales ?", "fr")
    assert "Je propose" in r["summary"]
    assert r["change_set"]["valid"]
