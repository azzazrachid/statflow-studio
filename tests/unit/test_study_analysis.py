"""The study's analysis project (Phase 4): generated from the exported data and run end to end."""

from __future__ import annotations

from pathlib import Path

import pytest

from statflow_core.project.sflow import load_project
from statflow_core.study.analysis import OUTCOMES, analysis_workflow, build_analysis_project
from statflow_core.study.models import Questionnaire, StudySession, TaskRecord


def _session(participant: str, condition: str, sus: int, tlx: int, seconds: float) -> StudySession:
    s = StudySession(participant=participant, condition=condition)
    s.profile.consent = True
    s.tasks = [
        TaskRecord(t, seconds=seconds / 5, finished_at="2026-12-22", success=True)
        for t in ("T1", "T2", "T3", "T4", "T5")
    ]
    s.questionnaire = Questionnaire(
        sus=[sus] * 10,
        tlx={
            "mental": tlx,
            "physical": tlx,
            "temporal": tlx,
            "performance": 100 - tlx,
            "effort": tlx,
            "frustration": tlx,
        },
        transparency=[sus] * 8,
        quiz=[1, 1, 1, 1, 1],
    )
    return s


@pytest.fixture
def sessions() -> list[StudySession]:
    # two participants, each in both conditions, with different gains so the paired tests run
    return [
        _session("P-1", "statflow", 5, 40, 300),
        _session("P-1", "external", 2, 70, 500),
        _session("P-2", "statflow", 4, 55, 380),
        _session("P-2", "external", 3, 80, 450),
    ]


def test_workflow_is_complete_and_named(sessions):
    wf = analysis_workflow()
    types = [n.type for n in wf.nodes]
    assert types.count("prep.pivot_wider") == len(OUTCOMES)
    assert types.count("stats.t_test_paired") == len(OUTCOMES)
    assert types.count("stats.wilcoxon") == len(OUTCOMES)
    assert "stats.adjust_p" in types
    adjust = next(n for n in wf.nodes if n.type == "stats.adjust_p")
    assert [e.target_port for e in wf.edges if e.target == adjust.id] == [f"test_{i}" for i in range(1, 9)]


def test_project_runs_on_the_merged_data(sessions, executor, tmp_path: Path):
    out = build_analysis_project(sessions, tmp_path)
    project = load_project(out["project_path"])
    results = executor.run(project.workflow, project_dir=tmp_path)
    statuses = {nid: r.status for nid, r in results.items()}
    assert all(s in ("done", "cached") for s in statuses.values()), statuses
    adjust = results["adjust"].outputs["report"]
    assert len(adjust.tables[0].rows) == 8
    # the merged CSV has one row per participant and condition, with a total time
    header = (tmp_path / "study_merged.csv").read_text(encoding="utf-8").splitlines()[0]
    assert "condition" in header and "total_seconds" in header
    assert len((tmp_path / "study_merged.csv").read_text(encoding="utf-8").splitlines()) == 5


def test_r_script_is_generated_from_the_same_workflow(sessions, tmp_path: Path):
    out = build_analysis_project(sessions, tmp_path)
    r = out["r_script"]
    assert "t.test(" in r and "wilcox.test(" in r and "p.adjust(" in r
    assert out["r_path"].read_text(encoding="utf-8") == r
    with pytest.raises(ValueError, match="No study session"):
        build_analysis_project([], tmp_path)
