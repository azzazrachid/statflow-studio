"""Study Mode export (Phase 4): one anonymised CSV per participant, a merged dataset and a data dictionary."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from statflow_core.study.models import StudySession
from statflow_core.study.scoring import (
    TLX_SCALES,
    TRANSPARENCY_ITEMS,
    nasa_tlx_mean,
    quiz_score,
    sus_grade,
    sus_score,
)
from statflow_core.study.tasks import TASK_IDS

_BASE = (
    "participant",
    "condition",
    "set",
    "started_at",
    "finished_at",
    "consent",
    "age_band",
    "gender",
    "field_of_study",
    "stats_experience",
    "languages",
)
_SCORES = ("sus_score", "sus_grade", "tlx_mean", "transparency_mean", "quiz_score")


def _task_columns(t: str) -> tuple[str, ...]:
    return (f"{t}_seconds", f"{t}_interactions", f"{t}_methods", f"{t}_result_hash", f"{t}_success")


def field_label(name: str) -> str:
    """A readable label for the data dictionary."""
    for t in TASK_IDS:
        if name.startswith(f"{t}_"):
            what = {
                "seconds": "time on task (s)",
                "interactions": "interactions",
                "methods": "node types used",
                "result_hash": "result fingerprint",
                "success": "task success (0/1)",
                "identical": "identical re-run (0/1)",
            }.get(name[len(t) + 1 :], "")
            return f"{t}: {what}"
    if name.startswith("sus_") and name[4:].isdigit():
        return f"SUS item {name[4:]}"
    if name.startswith("tlx_"):
        return f"NASA-TLX {name[4:]}"
    if name.startswith("transparency_") and name[13:].isdigit():
        return f"Transparency item {name[13:]}"
    if name.startswith("quiz_") and name[5:].isdigit():
        return f"Comprehension item {name[5:]}"
    return {
        "participant": "anonymous participant code",
        "condition": "tool (statflow or external)",
        "set": "task set (A or B)",
        "started_at": "session start",
        "finished_at": "session end",
        "consent": "informed consent (0/1)",
        "age_band": "age band",
        "gender": "gender",
        "field_of_study": "field of study",
        "stats_experience": "statistics experience",
        "languages": "languages read",
        "total_seconds": "total time on the tasks (s)",
        "sus_score": "SUS score (0–100)",
        "sus_grade": "SUS grade (Sauro & Lewis curved scale)",
        "tlx_mean": "NASA-TLX mean workload (0–100)",
        "transparency_mean": "perceived transparency (mean of 8 items)",
        "quiz_score": "comprehension quiz (number correct)",
    }.get(name, name)


def participant_row(s: StudySession) -> dict[str, Any]:
    row: dict[str, Any] = {
        "participant": s.participant,
        "condition": s.condition,
        "set": s.set,
        "started_at": s.started_at,
        "finished_at": s.finished_at,
        "consent": int(s.profile.consent),
        "age_band": s.profile.age_band,
        "gender": s.profile.gender,
        "field_of_study": s.profile.field_of_study,
        "stats_experience": s.profile.stats_experience,
        "languages": ";".join(s.profile.languages),
    }
    for t in TASK_IDS:
        rec = next((r for r in s.tasks if r.task_id == t), None)
        row[f"{t}_seconds"] = round(rec.seconds, 2) if rec else ""
        row[f"{t}_interactions"] = rec.interactions if rec else ""
        row[f"{t}_methods"] = ";".join(rec.methods) if rec else ""
        row[f"{t}_result_hash"] = rec.result_hash if rec else ""
        row[f"{t}_success"] = int(rec.success) if rec else ""
        if rec is not None and rec.identical_rerun is not None:
            row[f"{t}_identical"] = int(rec.identical_rerun)
    row["total_seconds"] = round(sum(r.seconds for r in s.tasks), 1) if s.tasks else ""
    q = s.questionnaire
    for i in range(10):
        row[f"sus_{i + 1}"] = q.sus[i] if i < len(q.sus) else ""
    for scale in TLX_SCALES:
        row[f"tlx_{scale}"] = q.tlx.get(scale, "")
    for i in range(TRANSPARENCY_ITEMS):
        row[f"transparency_{i + 1}"] = q.transparency[i] if i < len(q.transparency) else ""
    for i in range(5):
        row[f"quiz_{i + 1}"] = q.quiz[i] if i < len(q.quiz) else ""
    score = sus_score(q.sus) if len(q.sus) == 10 else None
    row["sus_score"] = round(score, 1) if score is not None else ""
    row["sus_grade"] = sus_grade(score) if score is not None else ""
    row["tlx_mean"] = round(nasa_tlx_mean(q.tlx), 1) if all(s in q.tlx for s in TLX_SCALES) else ""
    row["transparency_mean"] = (
        round(sum(q.transparency) / TRANSPARENCY_ITEMS, 2)
        if len(q.transparency) == TRANSPARENCY_ITEMS
        else ""
    )
    row["quiz_score"] = quiz_score(q.quiz) if q.quiz else ""
    return row


def merged_rows(sessions: list[StudySession]) -> tuple[list[str], list[dict[str, Any]]]:
    """The merged dataset: all rows on the same columns, in first-seen order."""
    rows = [participant_row(s) for s in sessions]
    columns: list[str] = []
    for row in rows:
        columns += [k for k in row if k not in columns]
    return columns, [{c: row.get(c, "") for c in columns} for row in rows]


def _write(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return path


def write_exports(sessions: list[StudySession], directory: Path) -> dict[str, Path]:
    """Write one CSV per participant, the merged dataset and the data dictionary; return their paths."""
    directory.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}
    for s in sessions:
        columns, rows = merged_rows([s])
        written[s.participant] = _write(directory / f"{s.participant}.csv", columns, rows)
    columns, rows = merged_rows(sessions)
    written["merged"] = _write(directory / "study_merged.csv", columns, rows)
    dictionary = [{"field": c, "label": field_label(c)} for c in columns]
    written["dictionary"] = _write(directory / "data_dictionary.csv", ["field", "label"], dictionary)
    return written
