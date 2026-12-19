"""Versioned node migrations (ADR 0023)."""

from __future__ import annotations

from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.nodes.registry import get_registry
from statflow_core.project import migrations as mig


def test_version_order_and_legacy_nodes():
    assert mig.version_key(None) < mig.version_key("1.0.0") < mig.version_key("1.10.0")
    assert mig.version_key("2.0.0") > mig.version_key("1.9.9")


def test_migrations_apply_in_order_once_and_are_idempotent(monkeypatch):
    monkeypatch.setattr(mig, "MIGRATIONS", {})
    calls = []

    @mig.migration("x.node", "2.0.0")
    def to2(p):
        calls.append(2)
        if "old" in p:
            p["new"] = p.pop("old") * 2
        return p

    @mig.migration("x.node", "1.5.0")
    def to15(p):
        calls.append(15)
        p.setdefault("added", True)
        return p

    out = mig.migrate_params("x.node", {"old": 3}, None, "2.0.0")
    assert out == {"new": 6, "added": True} and calls == [15, 2]
    assert mig.migrate_params("x.node", out, None, "2.0.0") == out  # idempotent
    assert mig.migrate_params("x.node", {"old": 3}, "2.0.0", "2.0.0") == {"old": 3}  # already current


def test_executor_migrates_before_running_and_api_reports_changes(monkeypatch):
    reg = get_registry()
    current = reg.get("explore.describe").version
    steps = {"explore.describe": [(current, lambda p: {k: v for k, v in p.items() if k != "legacy_flag"})]}
    monkeypatch.setattr(mig, "MIGRATIONS", steps)
    wf = Workflow.model_validate(
        {
            "nodes": [
                {"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
                {"id": "d", "type": "explore.describe", "params": {"legacy_flag": True}},
            ],
            "edges": [{"source": "r", "source_port": "table", "target": "d", "target_port": "table"}],
        }
    )
    res = Executor(reg, OutputCache()).run(wf)
    assert res["d"].status == "done"  # the unknown legacy parameter was migrated away
    migrated_wf, changed = mig.migrate_workflow(wf, reg)
    assert changed == {"d": {"version": current, "params": {}}}
    assert all(n.version for n in migrated_wf.nodes)
