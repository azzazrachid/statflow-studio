"""API tests (FastAPI TestClient)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from statflow_core.api.app import create_app

from ..conftest import STUDENTS, wf

WORKFLOW = wf(
    [
        {"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
        {"id": "desc", "type": "explore.describe"},
        {"id": "hist", "type": "viz.histogram", "params": {"column": "final_grade"}},
    ],
    [("read", "table", "desc", "table"), ("read", "table", "hist", "table")],
)


def client(token: str = "") -> TestClient:
    return TestClient(create_app(token=token))


def test_health_and_nodes():
    c = client()
    assert c.get("/api/health").json()["status"] == "ok"
    ids = {n["id"] for n in c.get("/api/nodes").json()}
    assert {"io.read_csv", "explore.describe", "viz.histogram"} <= ids


def test_run_returns_previews_and_interpretation():
    c = client()
    body = c.post("/api/workflow/run", json={"workflow": WORKFLOW}).json()
    r = body["results"]
    assert r["hist"]["outputs"]["chart"]["kind"] == "chart"
    assert r["hist"]["warnings"] == ["6 missing value(s) in 'final_grade' are not shown."]
    assert r["desc"]["outputs"]["table"]["kind"] == "table"
    assert "final_grade" in r["desc"]["info"]["interpretation"]
    again = c.post("/api/workflow/run", json={"workflow": WORKFLOW}).json()
    assert {x["status"] for x in again["results"].values()} == {"cached"}


def test_validate_and_structural_error():
    c = client()
    assert c.post("/api/workflow/validate", json={"workflow": WORKFLOW}).json()["valid"]
    bad = wf([{"id": "a", "type": "zz.top"}])
    assert not c.post("/api/workflow/validate", json={"workflow": bad}).json()["valid"]
    assert c.post("/api/workflow/run", json={"workflow": bad}).status_code == 422


def test_token_required_when_configured():
    c = client(token="s3cret")
    assert c.get("/api/health").status_code == 401
    assert c.get("/api/health", headers={"X-StatFlow-Token": "s3cret"}).status_code == 200


def test_sample_data_and_upload():
    c = client()
    samples = c.get("/api/sample-data").json()
    by_name = {x["name"]: x for x in samples}
    assert by_name["students.csv"]["uri"] == "sample://students.csv"
    assert {"survey.csv", "ab_test.csv", "churn.csv"} <= set(by_name)
    up = c.post(
        "/api/files/upload", files={"file": ("données élèves.csv", STUDENTS.read_bytes(), "text/csv")}
    )
    path = up.json()["path"]
    w = wf([{"id": "r", "type": "io.read_csv", "params": {"path": path}}])
    res = c.post("/api/workflow/run", json={"workflow": w}).json()
    assert res["results"]["r"]["outputs"]["table"]["n_rows"] == 300


def test_project_save_load_roundtrip(tmp_path):
    c = client()
    target = tmp_path / "مشروع" / "analysis"
    saved = c.post(
        "/api/project/save", json={"path": str(target), "project": {"title": "T", "workflow": WORKFLOW}}
    )
    assert saved.status_code == 200 and saved.json()["path"].endswith(".sflow")
    loaded = c.post("/api/project/load", json={"path": saved.json()["path"]}).json()
    assert loaded["title"] == "T" and len(loaded["workflow"]["nodes"]) == 3
    assert loaded["environment"]["statflow_core"]
    (tmp_path / "x.sflow").write_text('{"format": "other"}', encoding="utf-8")
    assert c.post("/api/project/load", json={"path": str(tmp_path / "x.sflow")}).status_code == 400


def test_templates_list_and_load():
    c = client()
    items = c.get("/api/templates").json()
    ids = {t["id"] for t in items}
    assert {"questionnaire", "compare_groups", "relationships"} <= ids
    assert all(t["title"] and t["description"] for t in items)
    proj = c.get("/api/templates/questionnaire").json()
    assert proj["format"] == "statflow-project" and proj["workflow"]["nodes"]
    run = c.post("/api/workflow/run", json={"workflow": proj["workflow"]}).json()
    assert all(r["status"] in ("done", "cached") for r in run["results"].values())
    assert c.get("/api/templates/..%2Fsecret").status_code == 404


def test_personal_templates_save_list_load_delete():
    c = client()
    wf = {
        "nodes": [{"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}],
        "edges": [],
    }
    saved = c.post(
        "/api/templates", json={"title": "Mon modèle — été", "description": "d", "workflow": wf}
    ).json()
    assert saved["id"] == "my_mon_modele_ete" and saved["personal"] is True
    again = c.post("/api/templates", json={"title": "Mon modèle — été", "workflow": wf}).json()
    assert again["id"] == "my_mon_modele_ete_2"
    ids = {t["id"]: t for t in c.get("/api/templates").json()}
    assert ids["my_mon_modele_ete"]["description"] == "d" and not ids["questionnaire"]["personal"]
    assert c.get("/api/templates/my_mon_modele_ete").json()["workflow"]["nodes"][0]["id"] == "r"
    assert c.delete("/api/templates/questionnaire").status_code == 403
    assert c.delete("/api/templates/my_mon_modele_ete").json() == {"deleted": True}
    assert c.get("/api/templates/my_mon_modele_ete").status_code == 404
