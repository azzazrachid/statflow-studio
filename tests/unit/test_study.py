"""Study Mode (Phase 4): scores, task definitions, anonymous sessions, export and translated texts."""

from __future__ import annotations

import csv

import pytest

from statflow_core.study import (
    TLX_SCALES,
    SessionStore,
    StudySession,
    TaskRecord,
    identical_rerun,
    matches_reference,
    methods_used,
    nasa_tlx_mean,
    new_participant_code,
    participant_row,
    quiz_score,
    result_fingerprint,
    sus_grade,
    sus_score,
    task,
    task_success,
    task_text,
    texts,
    write_exports,
)
from statflow_core.study.models import Questionnaire
from statflow_core.study.scoring import mean_item


# ----------------------------------------------------------------------------- scores (Appendix F)
def test_sus_score_worked_examples():
    assert sus_score([3] * 10) == 50  # neutral
    assert sus_score([5, 1, 5, 1, 5, 1, 5, 1, 5, 1]) == 100  # best
    assert sus_score([1, 5, 1, 5, 1, 5, 1, 5, 1, 5]) == 0  # worst
    assert sus_score([4, 2, 4, 2, 4, 2, 4, 2, 4, 2]) == 75


def test_sus_score_rejects_bad_answers():
    with pytest.raises(ValueError, match="10 answers"):
        sus_score([3] * 9)
    with pytest.raises(ValueError, match="1 to 5"):
        sus_score([3] * 9 + [6])


def test_sus_grades_follow_the_sauro_lewis_curved_scale():
    # Sauro & Lewis (2016), Table 8.5: lower bound of each grade.
    bounds = [
        (84.1, "A+"),
        (80.8, "A"),
        (78.9, "A-"),
        (77.2, "B+"),
        (74.1, "B"),
        (72.6, "B-"),
        (71.1, "C+"),
        (65.0, "C"),
        (62.7, "C-"),
        (51.7, "D"),
    ]
    for low, grade in bounds:
        assert sus_grade(low) == grade
        assert sus_grade(round(low - 0.1, 1)) != grade
    assert sus_grade(100) == "A+"
    assert sus_grade(68) == "C"  # the average SUS score sits in the middle of C
    assert sus_grade(51.6) == "F"
    assert sus_grade(0) == "F"


def test_nasa_tlx_uses_the_standard_anchors_and_averages():
    flat = dict.fromkeys(TLX_SCALES, 50)
    assert nasa_tlx_mean(flat) == 50
    # Hart & Staveland's performance scale runs from 0 = perfect to 100 = failure, the same direction as
    # the other five scales: perfect performance adds no workload, so nothing is reversed.
    perfect = {**flat, "performance": 0}
    assert nasa_tlx_mean(perfect) == pytest.approx(50 * 5 / 6)
    with pytest.raises(ValueError, match="Missing"):
        nasa_tlx_mean({"mental": 50})
    with pytest.raises(ValueError, match="0–100"):
        nasa_tlx_mean({**flat, "effort": 101})


def test_transparency_and_quiz_scores():
    assert mean_item([1, 2, 3, 4, 5, 1, 2, 3]) == 2.625
    with pytest.raises(ValueError, match="8 answers"):
        mean_item([1, 2, 3])
    assert quiz_score([1, 0, 1, 1, 0]) == 3
    with pytest.raises(ValueError, match=r"0 .*wrong"):
        quiz_score([1, 2])


# ----------------------------------------------------------------------------- tasks
def test_both_sets_define_the_five_tasks():
    for set_ in ("A", "B"):
        for task_id in ("T1", "T2", "T3", "T4", "T5"):
            defn = task(set_, task_id)
            assert defn.id == task_id and defn.set == set_
            assert (defn.reproduce and defn.template) or (defn.node and (defn.params or defn.target))
    with pytest.raises(ValueError, match="Unknown set"):
        task("C", "T1")
    with pytest.raises(ValueError, match="Unknown task"):
        task("A", "T9")


def test_matches_reference_and_success():
    defn = task("A", "T1")
    ok = [{"type": "stats.t_test_independent", "params": defn.params}]
    assert matches_reference(ok, defn) and task_success(defn, ok)
    assert not matches_reference([{"type": "stats.anova_oneway", "params": defn.params}], defn)
    assert not matches_reference([{"type": defn.node, "params": {**defn.params, "group": "gender"}}], defn)
    modification = task("A", "T4")
    assert task_success(modification, [{"type": modification.node, "params": modification.target}])
    reproduction = task("A", "T5")
    assert not task_success(reproduction, [], identical_rerun=False)
    assert task_success(reproduction, [], identical_rerun=True)


def test_methods_and_fingerprints():
    nodes = [
        {"type": "io.read_csv"},
        {"type": "stats.t_test_independent"},
        {"type": "stats.t_test_independent"},
    ]
    assert methods_used(nodes) == ["io.read_csv", "stats.t_test_independent"]
    a = result_fingerprint({"p": 0.01, "t": 2.5})
    b = result_fingerprint({"t": 2.5, "p": 0.01})
    assert a == b and identical_rerun({"p": 0.01, "t": 2.5}, {"t": 2.5, "p": 0.01})
    assert not identical_rerun({"p": 0.01}, {"p": 0.02})


# ----------------------------------------------------------------------------- sessions
def test_participant_code_is_anonymous_and_random():
    codes = {new_participant_code() for _ in range(20)}
    assert len(codes) == 20
    assert all(c.startswith("P-") and len(c) == 8 for c in codes)


def test_session_round_trip_and_store(tmp_path):
    s = StudySession(participant="P-TEST01", condition="external", set="B")
    s.profile.age_band = "18–24"
    s.tasks.append(TaskRecord("T1", "B", seconds=42.5, interactions=7, success=True))
    s.questionnaire = Questionnaire(sus=[3] * 10, tlx=dict.fromkeys(TLX_SCALES, 50))
    store = SessionStore(tmp_path)
    path = store.save(s)
    assert path.name == "P-TEST01_external.json"
    assert store.load("P-TEST01", "external") == s
    assert [x.participant for x in store.sessions()] == ["P-TEST01"]


def test_store_skips_damaged_files(tmp_path):
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    assert SessionStore(tmp_path).sessions() == []


def test_from_dict_ignores_unknown_fields():
    s = StudySession.from_dict({"participant": "P-1", "future_field": 1, "profile": {"gender": "F", "x": 2}})
    assert s.participant == "P-1" and s.profile.gender == "F"


# ----------------------------------------------------------------------------- export
def _session(code: str) -> StudySession:
    s = StudySession(participant=code)
    s.profile.consent = True
    s.profile.stats_experience = "some"
    s.tasks = [
        TaskRecord("T1", seconds=12.5, interactions=4, methods=["stats.t_test_independent"], success=True),
        TaskRecord("T5", seconds=60.0, interactions=9, success=True, identical_rerun=True),
    ]
    s.questionnaire = Questionnaire(
        sus=[3] * 10,
        tlx=dict.fromkeys(TLX_SCALES, 50),
        transparency=[4] * 8,
        quiz=[1, 1, 0, 1, 0],
    )
    return s


def test_participant_row_has_scores_and_no_personal_text():
    row = participant_row(_session("P-1"))
    assert row["sus_score"] == 50 and row["sus_grade"] == "F"
    assert row["tlx_mean"] == 50 and row["transparency_mean"] == 4
    assert row["quiz_score"] == 3
    assert row["T1_seconds"] == 12.5 and row["T5_identical"] == 1
    assert row["T2_success"] == ""
    assert "name" not in row and "email" not in row


def test_write_exports(tmp_path):
    paths = write_exports([_session("P-1"), _session("P-2")], tmp_path)
    assert set(paths) == {"P-1", "P-2", "merged", "dictionary"}
    with (tmp_path / "study_merged.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [r["participant"] for r in rows] == ["P-1", "P-2"]
    assert rows[0]["sus_score"] == "50.0"
    with (tmp_path / "data_dictionary.csv").open(encoding="utf-8") as f:
        labels = {r["field"]: r["label"] for r in csv.DictReader(f)}
    assert labels["T1_seconds"] == "T1: time on task (s)"
    assert labels["sus_score"] == "SUS score (0–100)"


# ----------------------------------------------------------------------------- texts
def test_texts_are_complete_in_three_languages():
    def keys(d: dict, prefix: str = "") -> set[str]:
        out = set()
        for k, v in d.items():
            out |= keys(v, f"{prefix}{k}.") if isinstance(v, dict) else {prefix + str(k)}
        return out

    en = keys(texts("en"))
    assert keys(texts("fr")) == en and keys(texts("ar")) == en
    for lang in ("en", "fr", "ar"):
        assert len(texts(lang)["sus"]["items"]) == 10
        assert len(texts(lang)["transparency"]["items"]) == 8
        assert set(texts(lang)["tlx"]["scales"]) == set(TLX_SCALES)
        for t in ("T1", "T2", "T3", "T4", "T5"):
            for set_ in ("A", "B"):
                assert task_text(t, set_, lang)["brief"]
    assert task_text("T1", "A", "ar")["title"] == "مقارنة مجموعتين"
