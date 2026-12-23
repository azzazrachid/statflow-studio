"""Local usage log (Phase 4): off by default, sanitised events, summary, export, clear and API."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.telemetry import Telemetry, clean


def test_off_by_default_and_records_nothing(tmp_path: Path):
    t = Telemetry(tmp_path)
    assert t.enabled() is False
    assert t.record("run", {"nodes": 3}) is None
    assert t.events() == [] and not t.events_path.exists()


def test_enable_record_and_summarise(tmp_path: Path):
    t = Telemetry(tmp_path)
    assert t.set_enabled(True) is True
    entry = t.record("run", {"nodes": 3, "errors": 1, "ms": 12.5})
    assert entry and entry["event"] == "run"
    t.record("run", {"nodes": 2, "errors": 0})
    t.record("first_result", {"ms": 800})
    assert [e["event"] for e in t.events()] == ["run", "run", "first_result"]
    s = t.summary()
    assert s["runs"] == 2 and s["runs_with_errors"] == 1 and s["node_errors"] == 1
    assert s["median_time_to_first_value_ms"] == 800
    assert s["features"] == ["first_result", "run"]


def test_clean_keeps_only_small_flat_values():
    kept = clean(
        "run",
        {"nodes": 3, "ok": True, "name": "export", "nested": {"a": 1}, "long": "x" * 61, "bad key!": 1},
    )
    assert kept == {"nodes": 3, "ok": True, "name": "export"}
    with pytest.raises(ValueError, match="Invalid event name"):
        clean("Run with spaces")


def test_export_and_clear(tmp_path: Path):
    t = Telemetry(tmp_path)
    t.set_enabled(True)
    t.record("feature", {"name": "report_export"})
    assert json.loads(t.export().strip())["props"] == {"name": "report_export"}
    csv_text = t.export("csv")
    assert csv_text.splitlines()[0] == "at,event,props" and "feature" in csv_text
    assert t.clear() == 1 and t.events() == [] and t.clear() == 0


def test_broken_lines_are_skipped(tmp_path: Path):
    t = Telemetry(tmp_path)
    t.set_enabled(True)
    t.events_path.write_text('{"event": "run", "props": {}}\nnot json\n', encoding="utf-8")
    assert [e["event"] for e in t.events()] == ["run"]


def test_api_round_trip():
    c = TestClient(create_app(token=""))
    assert c.get("/api/telemetry/settings").json()["enabled"] is False
    assert c.post("/api/telemetry/events", json={"event": "run", "props": {"nodes": 1}}).json() == {
        "recorded": False
    }
    assert c.put("/api/telemetry/settings", json={"enabled": True}).json() == {"enabled": True}
    assert c.post("/api/telemetry/events", json={"event": "run", "props": {"nodes": 1}}).json() == {
        "recorded": True
    }
    assert c.post("/api/telemetry/events", json={"event": "Bad Name"}).status_code == 422
    assert c.get("/api/telemetry/summary").json()["runs"] == 1
    assert "run" in c.get("/api/telemetry/export").json()["text"]
    assert c.get("/api/telemetry/export?format=csv").json()["format"] == "csv"
    assert c.delete("/api/telemetry").json() == {"cleared": 1}
    assert c.get("/api/telemetry/settings").json()["events"] == 0
