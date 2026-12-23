"""Reproducibility certificate (Phase 4): re-run comparison, fingerprint and rendering."""

from __future__ import annotations

from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.graph import Workflow
from statflow_core.reports.certificate import certificate, fingerprint, verify
from statflow_core.reports.render import render

from ..conftest import wf


def _workflow() -> Workflow:
    return Workflow.model_validate(
        wf(
            [
                {"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
                {
                    "id": "ttest",
                    "type": "stats.t_test_independent",
                    "params": {"outcome": "final_grade", "group": "tutoring"},
                },
            ],
            [("read", "table", "ttest", "table")],
        )
    )


def test_verify_compares_each_step_with_its_saved_hash(executor):
    workflow = _workflow()
    saved = {nid: (r.hash or "") for nid, r in executor.run(workflow).items()}
    assert verify(workflow, saved, executor)["identical"] is True
    changed = {**saved, "ttest": "0" * 64}
    out = verify(workflow, changed, executor)
    assert out["identical"] is False and out["changed"] == 1
    assert next(r for r in out["nodes"] if r["node"] == "ttest")["status"] == "changed"


def test_fingerprint_ignores_order_and_follows_values():
    assert fingerprint({"a": "1", "b": "2"}, []) == fingerprint({"b": "2", "a": "1"}, [])
    assert fingerprint({"a": "1"}, []) != fingerprint({"a": "2"}, [])
    files = [{"file": "d.csv", "sha256": "x"}]
    assert fingerprint({"a": "1"}, files) != fingerprint({"a": "1"}, [])


def test_certificate_renders_in_every_format(executor, tmp_path):
    workflow = _workflow()
    saved = {nid: (r.hash or "") for nid, r in executor.run(workflow).items()}
    doc = certificate(workflow, saved, title="Chapter 4", verification=verify(workflow, saved, executor))
    for fmt in ("html", "docx", "pdf"):
        assert len(render(doc, fmt, "apa")) > 1000
    html = render(doc, "html", "apa").decode("utf-8")
    assert "Chapter 4" in html and "Re-run identical" in html
    unverified = certificate(workflow, saved, language="ar")
    assert "غير مُتحقَّق منها" in render(unverified, "html", "apa").decode("utf-8")


def test_api_certificate(executor):
    c = TestClient(create_app(token=""))
    workflow = _workflow()
    saved = {nid: (r.hash or "") for nid, r in executor.run(workflow).items()}
    workflow = workflow.model_dump()
    r = c.post(
        "/api/reproducibility/certificate",
        json={
            "workflow": workflow,
            "result_hashes": saved,
            "format": "pdf",
            "title": "Pilot",
            "verify": True,
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["filename"] == "Pilot.pdf" and body["content_base64"]
    assert body["verification"]["identical"] is True
    assert (
        c.post("/api/reproducibility/certificate", json={"workflow": workflow, "format": "exe"}).status_code
        == 422
    )
