"""Histogram v2 (Stage 1): rules, groups, y scales, overlays, styling, and the v1 migration."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.nodes.registry import get_registry
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.paths import sample_data_dir
from statflow_core.project.migrations import migrate_params

REG = get_registry()
STUDENTS = sample_data_dir() / "students.csv"


def _run(params, df=None):
    m = REG.get("viz.histogram")
    ctx = NodeContext(node_id="h", manifest_dir=m.directory, data_dir=m.directory, manifest=m.data)
    df = pd.read_csv(STUDENTS) if df is None else df
    return m.run_function()({"table": df}, m.resolve_params(params), ctx), ctx


@pytest.mark.parametrize("rule", ["auto", "fd", "sturges", "scott"])
def test_named_rules_match_numpy(rule):
    out, _ = _run({"column": "study_hours", "bins_rule": rule})
    x = pd.read_csv(STUDENTS)["study_hours"].dropna().to_numpy(float)
    counts, edges = np.histogram(x, bins=rule)
    assert out["bins"]["count"].tolist() == counts.tolist()
    assert np.allclose(out["bins"]["bin_start"], edges[:-1])


def test_fixed_width_covers_every_value():
    df = pd.DataFrame({"v": [0.0, 0.4, 1.0, 2.5, 3.0]})
    out, _ = _run({"bins_rule": "width", "bin_width": 1}, df)
    assert out["bins"]["bin_start"].tolist() == [0.0, 1.0, 2.0]
    assert out["bins"]["count"].sum() == 5
    with pytest.raises(NodeError) as exc:
        _run({"bins_rule": "width", "bin_width": 0.000001}, df)
    assert exc.value.code == "too_many_bins"


def test_y_scales_and_overlays():
    out, _ = _run(
        {"column": "study_hours", "y_scale": "percent", "normal_curve": True, "density_curve": True}
    )
    spec = out["chart"]
    bars, curves = spec["layer"][0], spec["layer"][1]
    assert pytest.approx(sum(r["percent"] for r in bars["data"]["values"])) == 100.0
    assert {r["curve"] for r in curves["data"]["values"]} == {"Kernel density", "Normal"}
    out, _ = _run({"column": "study_hours", "y_scale": "density"})
    vals = out["chart"]["data"]["values"]
    assert pytest.approx(sum(r["density"] * (r["bin_end"] - r["bin_start"]) for r in vals)) == 1.0


def test_groups_share_edges_and_one_dataset():
    out, _ = _run({"column": "study_hours", "group": "track", "mean_line": True})
    spec = out["chart"]
    assert spec["facet"]["row"]["field"] == "track" and spec["spec"]["width"] == 240
    rows = spec["data"]["values"]
    bars = [r for r in rows if r["_layer"] == "bar"]
    starts = {g: [r["bin_start"] for r in bars if r["track"] == g] for g in {r["track"] for r in bars}}
    assert len({tuple(v) for v in starts.values()}) == 1  # same intervals in every panel
    assert sum(r["count"] for r in bars) == out["bins"]["count"].sum()
    assert any(r["_layer"] == "rule" for r in rows)


def test_styling_is_cosmetic_only():
    base, _ = _run({"column": "study_hours"})
    styled, _ = _run(
        {
            "column": "study_hours",
            "fill_color": "#E69F00",
            "title": "Heures d'étude",
            "x_label": "heures",
            "show_grid": False,
            "caption": "Source : enquête",
            "opacity": 0.5,
        }
    )
    pd.testing.assert_frame_equal(base["bins"], styled["bins"])
    s = styled["chart"]
    assert s["mark"]["color"] == "#e69f00" and s["title"]["text"] == "Heures d'étude"
    assert s["title"]["subtitle"] == "Source : enquête" and s["encoding"]["x"]["axis"] == {"grid": False}
    assert "n = " in s["usermeta"]["statflow"]["caption"]


def test_migration_from_v1():
    assert migrate_params("viz.histogram", {"column": "a", "bins": 0}, "1.1.0", "2.0.0") == {
        "column": "a",
        "bins_rule": "auto",
    }
    once = migrate_params("viz.histogram", {"bins": 12}, None, "2.0.0")
    assert once == {"bins": 12, "bins_rule": "count"}
    assert migrate_params("viz.histogram", once, None, "2.0.0") == once  # idempotent


def test_old_workflow_gives_identical_bins():
    """A v1 workflow (bins 0 = automatic, no version) runs as before: same intervals and counts."""
    wf = Workflow.model_validate(
        {
            "nodes": [
                {"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
                {"id": "h", "type": "viz.histogram", "params": {"column": "final_grade", "bins": 0}},
                {"id": "k", "type": "viz.histogram", "params": {"column": "final_grade", "bins": 7}},
            ],
            "edges": [
                {"source": "r", "source_port": "table", "target": "h", "target_port": "table"},
                {"source": "r", "source_port": "table", "target": "k", "target_port": "table"},
            ],
        }
    )
    res = Executor(REG, OutputCache()).run(wf)
    x = pd.read_csv(STUDENTS)["final_grade"].dropna().to_numpy(float)
    assert res["h"].outputs["bins"]["count"].tolist() == np.histogram(x, bins="auto")[0].tolist()
    assert res["k"].outputs["bins"]["count"].tolist() == np.histogram(x, bins=7)[0].tolist()


def test_look_only_changes_re_render_without_recomputing(monkeypatch):
    """affects_cache: false settings stay out of the hash; the cached intervals are redrawn (ADR 0023)."""
    module = REG.get("viz.histogram").module()
    calls = []
    real = module.bin_edges
    monkeypatch.setattr(module, "bin_edges", lambda v, p: calls.append(1) or real(v, p))

    def wf(params):
        return Workflow.model_validate(
            {
                "nodes": [
                    {"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
                    {"id": "h", "type": "viz.histogram", "params": {"column": "final_grade", **params}},
                ],
                "edges": [{"source": "r", "source_port": "table", "target": "h", "target_port": "table"}],
            }
        )

    ex = Executor(REG, OutputCache())
    first = ex.run(wf({}))["h"]
    assert first.status == "done" and len(calls) == 1
    styled = ex.run(wf({"fill_color": "#d55e00", "title": "Notes", "y_scale": "percent", "mean_line": True}))[
        "h"
    ]
    assert styled.status == "cached" and len(calls) == 1  # nothing recomputed
    assert styled.hash == first.hash and "rendered_ms" in styled.info
    spec = styled.outputs["chart"]
    assert spec["layer"][0]["mark"]["color"] == "#d55e00" and spec["title"]["text"] == "Notes"
    pd.testing.assert_frame_equal(styled.outputs["bins"], first.outputs["bins"])
    assert styled.info["interpretation"] == first.info["interpretation"]
    other = ex.run(wf({"bins_rule": "sturges"}))["h"]  # analytical: recomputed
    assert other.status == "done" and len(calls) == 2
