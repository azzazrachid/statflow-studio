"""StatFlow Hub (workflow marketplace): search, details, install with compatibility checks, uninstall, API."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.hub import HubError, HubLibrary, at_least, version_tuple


def test_search_by_method_category_and_keyword():
    library = HubLibrary()
    assert {"compare_groups", "ab_test", "thesis_chapter4"} <= {w.id for w in library.search("t-test")}
    assert {w.id for w in library.search(category="survey")} == {
        "questionnaire",
        "satisfaction_dashboard",
    }
    assert {w.id for w in library.search(method="logistic regression")} == {"customer_churn"}
    assert {w.id for w in library.search("likert")} == {"questionnaire"}
    assert "means" in library.categories() and "t-test" in library.methods()
    assert library.get("compare_groups").badges == ["official", "verified"]
    with pytest.raises(HubError, match="Unknown workflow"):
        library.get("nope")


def test_install_open_and_uninstall():
    library = HubLibrary()
    workflow = library.install("compare_groups")
    assert workflow.installed and (library.directory / "compare_groups.sflow").is_file()
    assert [w.id for w in library.installed()] == ["compare_groups"]
    assert library.get("compare_groups").installed
    assert library.project("compare_groups").workflow.nodes
    library.install("compare_groups")  # an update, not a duplicate
    assert [w.id for w in library.installed()] == ["compare_groups"]
    assert library.uninstall("compare_groups") is True
    assert library.installed() == [] and not (library.directory / "compare_groups.sflow").exists()
    assert library.uninstall("compare_groups") is False


def _index(tmp_path: Path, **overrides) -> HubLibrary:
    entry = {
        "id": "demo",
        "title": "Demo",
        "file": "templates/compare_groups.sflow",
        "category": "means",
        "methods": ["t-test"],
        **overrides,
    }
    path = tmp_path / "index.json"
    path.write_text(json.dumps([entry]), encoding="utf-8")
    return HubLibrary(directory=tmp_path / "hub", index_path=path)


def test_min_app_version_is_checked(tmp_path: Path):
    library = _index(tmp_path, min_app_version="99.0.0")
    with pytest.raises(HubError, match=r"99\.0\.0 or newer"):
        library.install("demo")
    assert not (tmp_path / "hub" / "demo.sflow").exists()


def test_missing_nodes_block_the_install(tmp_path: Path):
    bad = tmp_path / "bad.sflow"
    bad.write_text(
        json.dumps(
            {
                "format": "statflow-project",
                "format_version": 1,
                "title": "Bad",
                "workflow": {"nodes": [{"id": "x", "type": "nope.unknown", "params": {}}], "edges": []},
            }
        ),
        encoding="utf-8",
    )
    path = tmp_path / "index.json"
    path.write_text(json.dumps([{"id": "bad", "title": "Bad", "file": str(bad)}]), encoding="utf-8")
    library = HubLibrary(directory=tmp_path / "hub", index_path=path)
    assert library.missing_nodes("bad") == ["nope.unknown"]
    with pytest.raises(HubError, match=r"nope\.unknown"):
        library.install("bad")


def test_version_helpers():
    assert version_tuple("1.0.0-4") == (1, 0, 0, 4)
    assert at_least("1.0.0", "0.6.0") and at_least("2.6.7", "2.6") and not at_least("1.19.3", "2.6")


def test_api_round_trip():
    c = TestClient(create_app(token=""))
    index = c.get("/api/hub", params={"q": "questionnaire"}).json()
    assert [w["id"] for w in index["workflows"]] == ["questionnaire"]
    detail = c.get("/api/hub/compare_groups").json()
    assert detail["workflow"]["installed"] is False and detail["missing_nodes"] == []
    assert detail["project"]["workflow"]["nodes"]
    assert c.post("/api/hub/compare_groups/install").json()["installed"] is True
    assert [w["id"] for w in c.get("/api/hub/installed").json()] == ["compare_groups"]
    assert c.get("/api/hub/nope").status_code == 404
    assert c.delete("/api/hub/compare_groups").json() == {"uninstalled": True}
