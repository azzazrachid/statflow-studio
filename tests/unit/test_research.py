"""StatFlow Research (R1): the research project model, its store and its API."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.research import (
    QuestionnaireItem,
    Reference,
    ResearchError,
    ResearchProject,
    ResearchStore,
    Variable,
)


def test_create_list_load_update_delete(tmp_path: Path):
    store = ResearchStore(tmp_path)
    p = store.create("Impact of tutoring on grades", "thesis", "fr")
    assert p.id == "impact-of-tutoring-on-grades" and p.language == "fr"
    second = store.create("Impact of tutoring on grades")
    assert second.id == "impact-of-tutoring-on-grades-2"
    assert next(x["id"] for x in store.summaries()) in {p.id, second.id}
    updated = store.update(
        p.id,
        {
            "problematique": "Does tutoring improve grades?",
            "hypotheses": ["Tutored students score higher."],
            "variables": [
                {"name": "tutoring", "role": "independent", "measure": "binary"},
                {"name": "final_grade", "role": "dependent", "measure": "scale"},
            ],
            "references": [{"authors": "Doe, J.", "year": "2024", "title": "Tutoring"}],
        },
    )
    assert updated.problematique and len(updated.variables) == 2
    assert isinstance(updated.variables[1], Variable) and updated.variables[1].role == "dependent"
    assert isinstance(updated.references[0], Reference)
    loaded = store.load(p.id)
    assert loaded.hypotheses == ["Tutored students score higher."]
    assert store.delete(p.id) is True
    assert store.delete(p.id) is False
    with pytest.raises(ResearchError, match="Unknown research project"):
        store.load(p.id)


def test_validation_refuses_inconsistent_projects(tmp_path: Path):
    store = ResearchStore(tmp_path)
    p = store.create("A study")
    with pytest.raises(ResearchError, match="same name"):
        store.update(
            p.id,
            {"variables": [{"name": "x"}, {"name": "X"}]},
        )
    with pytest.raises(ResearchError, match="role"):
        store.update(p.id, {"variables": [{"name": "x", "role": "magic"}]})
    with pytest.raises(ResearchError, match="authors"):
        store.update(p.id, {"references": [{"authors": "  "}]})
    with pytest.raises(ResearchError, match="kind"):
        store.create("Another", kind="novel")
    with pytest.raises(ResearchError, match="title"):
        store.create("   ")
    assert store.load(p.id).variables == []


def test_stages_follow_the_content():
    p = ResearchProject(id="x", title="T", problematique="Why?")
    stages = p.stages()
    assert stages["topic"] is True and stages["literature"] is False
    assert p.next_stage() == "literature"
    p.references = [Reference(authors="Doe")]
    p.variables = [Variable("age")]
    p.hypotheses = ["H1"]
    p.questionnaire = [QuestionnaireItem("q1", "How old are you?", "rating")]
    p.datasets = [{"name": "data.csv"}]
    p.analyses = [{"node": "t", "summary": "p = .01"}]
    p.documents = [{"name": "thesis.docx", "kind": "final"}]
    done = p.stages()
    assert all(done[s] for s in ("literature", "design", "hypotheses", "questionnaire", "data"))
    assert done["interpretation"] and done["document"]
    assert p.next_stage() is None or p.next_stage() in ("analysis", "writing")


def test_from_dict_ignores_unknown_fields_and_parses_nested():
    p = ResearchProject.from_dict(
        {
            "id": "x",
            "future": 1,
            "variables": [{"name": "a", "role": "control", "unknown": 2}],
            "questionnaire": [{"id": "q1", "text": "T?", "kind": "choice", "options": ["a", "b"]}],
        }
    )
    assert p.variables[0].role == "control"
    assert p.questionnaire[0].options == ["a", "b"]
    assert p.to_dict()["id"] == "x"


def test_api_round_trip():
    c = TestClient(create_app(token=""))
    index = c.get("/api/research").json()
    assert "thesis" in index["kinds"] and "analysis" in index["stages"]
    created = c.post("/api/research", json={"title": "Pilot study", "kind": "article"}).json()
    pid = created["project"]["id"]
    assert created["next_stage"] == "topic"
    patched = c.patch(
        f"/api/research/{pid}",
        json={"patch": {"problematique": "Does it work?", "objectives": ["Measure it"]}},
    ).json()
    assert patched["project"]["objectives"] == ["Measure it"]
    assert patched["stages"]["topic"] is True
    assert patched["next_stage"] == "literature"
    assert c.patch(f"/api/research/{pid}", json={"patch": {"kind": "novel"}}).status_code == 422
    assert c.get("/api/research/nope").status_code == 404
    assert c.delete(f"/api/research/{pid}").json() == {"deleted": True}
    assert c.delete("/api/research/bad id!").json() == {"deleted": False}
