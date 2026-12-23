"""Study Mode API (Phase 4): sessions, task checks, questionnaires and export over HTTP."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.paths import templates_dir
from statflow_core.project.sflow import load_project

CONSENT = {"consent": True, "age_band": "18–24", "stats_experience": "some"}


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(token=""))


def _start(client: TestClient, **body) -> dict:
    r = client.post("/api/study/sessions", json={"condition": "statflow", "set": "A", **body})
    assert r.status_code == 200, r.text
    return r.json()


def test_config_and_texts(client: TestClient):
    cfg = client.get("/api/study/config").json()
    assert cfg["conditions"] == ["statflow", "external"]
    assert cfg["sets"] == ["A", "B"] and cfg["tasks"] == ["T1", "T2", "T3", "T4", "T5"]
    assert {
        "task_id": "T5",
        "set": "A",
        "dataset": "",
        "template": "thesis_chapter4",
        "reproduce": True,
    } in cfg["task_meta"]
    fr = client.get("/api/study/texts?lang=fr").json()
    assert fr["sus"]["items"][0].startswith("Je pense")


def test_sessions_require_consent_and_are_saved(client: TestClient):
    assert client.post("/api/study/sessions", json={}).status_code == 422
    s = _start(client, profile=CONSENT)
    code = s["participant"]
    assert code.startswith("P-") and s["condition"] == "statflow" and s["set"] == "A"
    assert s["profile"]["consent"] is True and s["profile"]["age_band"] == "18–24"
    assert [x["participant"] for x in client.get("/api/study/sessions").json()] == [code]
    assert client.get(f"/api/study/sessions/{code}?condition=statflow").json() == s
    # resuming the same code does not create a second session
    again = _start(client, participant=code)
    assert again["participant"] == code
    assert len(client.get("/api/study/sessions").json()) == 1
    assert client.get("/api/study/sessions/P-NOPE?condition=statflow").status_code == 404


def test_both_conditions_for_one_participant(client: TestClient):
    code = _start(client, profile=CONSENT)["participant"]
    second = _start(client, participant=code, condition="external")
    assert second["participant"] == code and second["condition"] == "external"
    assert second["profile"]["consent"] is True  # the profile is reused for the second condition
    assert len(client.get("/api/study/sessions").json()) == 2
    assert client.get(f"/api/study/sessions/{code}").status_code == 404  # the condition is required


def test_bad_condition_and_set_are_refused(client: TestClient):
    bad = client.post("/api/study/sessions", json={"condition": "paper", "set": "A", "profile": CONSENT})
    assert bad.status_code == 422
    bad = client.post("/api/study/sessions", json={"condition": "statflow", "set": "C", "profile": CONSENT})
    assert bad.status_code == 422


def test_update_records_tasks_and_questionnaire(client: TestClient):
    code = _start(client, profile=CONSENT)["participant"]
    tasks = [
        {
            "task_id": "T1",
            "set": "A",
            "seconds": 95.5,
            "interactions": 12,
            "methods": ["stats.t_test_independent"],
            "success": True,
        }
    ]
    bad = client.patch(
        f"/api/study/sessions/{code}?condition=statflow", json={"questionnaire": {"sus": [3] * 9}}
    )
    assert bad.status_code == 422 and "10 answers" in bad.json()["detail"]
    r = client.patch(
        f"/api/study/sessions/{code}?condition=statflow",
        json={
            "tasks": tasks,
            "questionnaire": {"sus": [3] * 10, "tlx": {"mental": 40}, "quiz": [1, 0]},
            "finished": True,
        },
    )
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["tasks"][0]["seconds"] == 95.5 and s["questionnaire"]["sus"] == [3] * 10
    assert s["finished_at"]
    assert client.patch("/api/study/sessions/P-NOPE?condition=statflow", json={}).status_code == 404


def test_check_task_from_the_workflow(client: TestClient):
    def check(task_id: str, nodes: list[dict], set_: str = "A") -> dict:
        r = client.post(
            "/api/study/check",
            json={"task_id": task_id, "set": set_, "workflow": {"nodes": nodes, "edges": []}},
        )
        assert r.status_code == 200, r.text
        return r.json()

    right = check(
        "T1",
        [
            {
                "id": "t",
                "type": "stats.t_test_independent",
                "params": {"outcome": "final_grade", "group": "tutoring"},
            }
        ],
    )
    assert right["success"] is True and right["methods"] == ["stats.t_test_independent"]
    assert right["identical_rerun"] is None
    wrong = check(
        "T1",
        [
            {
                "id": "t",
                "type": "stats.t_test_independent",
                "params": {"outcome": "math_score", "group": "tutoring"},
            }
        ],
    )
    assert wrong["success"] is False
    assert (
        client.post(
            "/api/study/check", json={"task_id": "T9", "set": "A", "workflow": {"nodes": [], "edges": []}}
        ).status_code
        == 422
    )


def test_check_reproduction_compares_hashes(client: TestClient):
    template = load_project(templates_dir() / "questionnaire.sflow").workflow
    body = {"task_id": "T5", "set": "B", "workflow": template.model_dump()}
    r = client.post("/api/study/check", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["identical_rerun"] is True and out["success"] is True
    changed = template.model_dump()
    node = next(n for n in changed["nodes"] if n["type"] == "survey.reliability")
    node["params"] = {**node["params"], "confidence": 0.9}
    r = client.post("/api/study/check", json={**body, "workflow": changed})
    assert r.json()["identical_rerun"] is False and r.json()["success"] is False


def test_export_writes_anonymised_files(client: TestClient):
    assert client.post("/api/study/export", json={}).status_code == 404
    code = _start(client, profile=CONSENT)["participant"]
    client.patch(
        f"/api/study/sessions/{code}?condition=statflow",
        json={
            "tasks": [{"task_id": "T1", "seconds": 10, "success": True}],
            "questionnaire": {"sus": [3] * 10, "tlx": {"mental": 50}},
        },
    )
    r = client.post("/api/study/export", json={})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["files"]["merged"].endswith("study_merged.csv")
    assert "participant" in out["columns"] and code in out["merged_csv"]
    assert "sus_score" in out["columns"]
    # only the chosen participant is exported
    r = client.post("/api/study/export", json={"participants": ["P-NOPE"]})
    assert r.status_code == 404
