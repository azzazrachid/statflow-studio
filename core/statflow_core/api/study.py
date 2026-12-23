"""Study Mode endpoints (Phase 4, §14.1): sessions, task checks, questionnaires and anonymised export.

The tasks open real sample data and templates; a task is judged from the workflow the participant built
(T5 is judged by an identical re-run: same node hashes as the reference template).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from statflow_core.graph import Executor, Workflow, WorkflowError
from statflow_core.paths import templates_dir
from statflow_core.project.sflow import load_project
from statflow_core.study import (
    CONDITIONS,
    LANGUAGES,
    SETS,
    TASK_IDS,
    SessionStore,
    StudySession,
    methods_used,
    task,
    task_success,
    texts,
    write_exports,
)
from statflow_core.study.analysis import build_analysis_project
from statflow_core.study.export import merged_rows
from statflow_core.study.models import Profile, new_participant_code, now
from statflow_core.study.scoring import TLX_SCALES, nasa_tlx_mean, quiz_score, sus_score

router = APIRouter(prefix="/api/study")


class StartSession(BaseModel):
    condition: str = "statflow"
    set: str = "A"
    profile: dict[str, Any] = Field(default_factory=dict)
    participant: str | None = None  # given to resume an interrupted session


class SessionUpdate(BaseModel):
    profile: dict[str, Any] | None = None
    tasks: list[dict[str, Any]] | None = None
    questionnaire: dict[str, Any] | None = None
    finished: bool = False


class CheckRequest(BaseModel):
    task_id: str
    set: str
    workflow: Workflow


class ExportRequest(BaseModel):
    participants: list[str] | None = None


def _store() -> SessionStore:
    return SessionStore()


def _load(participant: str, condition: str = "") -> StudySession:
    store = _store()
    if not store.path(participant, condition).is_file():
        raise HTTPException(status_code=404, detail="Unknown study session.")
    return store.load(participant, condition)


def _questionnaire_errors(q: dict[str, Any]) -> str | None:
    """Run the scores so that an out-of-range answer is refused before it is saved."""
    try:
        if q.get("sus"):
            sus_score(q["sus"])
        if q.get("tlx") and all(s in q["tlx"] for s in TLX_SCALES):
            nasa_tlx_mean(q["tlx"])
        if q.get("quiz"):
            quiz_score(q["quiz"])
    except (ValueError, TypeError) as exc:
        return str(exc)
    return None


@router.get("/config")
def config() -> dict[str, Any]:
    return {
        "conditions": list(CONDITIONS),
        "sets": list(SETS),
        "tasks": list(TASK_IDS),
        "languages": list(LANGUAGES),
        "task_meta": [
            {
                "task_id": t,
                "set": s,
                "dataset": task(s, t).dataset,
                "template": task(s, t).template,
                "reproduce": task(s, t).reproduce,
            }
            for s in SETS
            for t in TASK_IDS
        ],
    }


@router.get("/texts")
def get_texts(lang: str = "en") -> dict[str, Any]:
    return texts(lang)


@router.post("/sessions")
def start_session(req: StartSession) -> dict[str, Any]:
    store = _store()
    if req.condition not in CONDITIONS:
        raise HTTPException(status_code=422, detail="Choose the StatFlow or the external-tool condition.")
    if req.set not in SETS:
        raise HTTPException(status_code=422, detail="Choose task set A or B.")
    if req.participant and store.path(req.participant, req.condition).is_file():
        session = store.load(req.participant, req.condition)
    else:
        # the same person does both conditions: a second session reuses their profile (and consent)
        previous = (
            next((s for s in store.sessions() if s.participant == req.participant), None)
            if req.participant
            else None
        )
        session = StudySession(
            participant=req.participant or new_participant_code(),
            condition=req.condition,
            set=req.set,
            profile=previous.profile if previous else Profile(),
        )
    if req.profile:
        merged = {**session.to_dict(), "profile": {**session.profile.__dict__, **req.profile}}
        session = StudySession.from_dict(merged)
    if not session.profile.consent:
        raise HTTPException(status_code=422, detail="Informed consent is required before starting.")
    store.save(session)
    return session.to_dict()


@router.get("/sessions")
def list_sessions() -> list[dict[str, Any]]:
    return [
        {
            "participant": s.participant,
            "condition": s.condition,
            "set": s.set,
            "started_at": s.started_at,
            "finished_at": s.finished_at,
            "tasks_done": len([t for t in s.tasks if t.finished_at]),
        }
        for s in _store().sessions()
    ]


@router.get("/sessions/{participant}")
def get_session(participant: str, condition: str = "") -> dict[str, Any]:
    return _load(participant, condition).to_dict()


@router.patch("/sessions/{participant}")
def update_session(participant: str, req: SessionUpdate, condition: str = "") -> dict[str, Any]:
    session = _load(participant, condition)
    changes = req.model_dump(exclude_none=True)
    changes.pop("finished", None)
    if "questionnaire" in changes:
        error = _questionnaire_errors(changes["questionnaire"])
        if error:
            raise HTTPException(status_code=422, detail=error)
    session = StudySession.from_dict({**session.to_dict(), **changes})
    if req.finished:
        session.finished_at = now()
    _store().save(session)
    return session.to_dict()


@router.post("/check")
def check_task(req: CheckRequest, request: Request) -> dict[str, Any]:
    """Judge a task from the participant's workflow (T5 also compares the run with the reference)."""
    try:
        defn = task(req.set, req.task_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    nodes = req.workflow.model_dump()["nodes"]
    identical: bool | None = None
    if defn.reproduce:
        executor: Executor = request.app.state.executor
        reference = load_project(templates_dir() / f"{defn.template}.sflow").workflow
        try:
            ref_results = executor.run(reference)
            my_results = executor.run(req.workflow)
        except (WorkflowError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
        ref_hashes = {
            nid: r.hash for nid, r in ref_results.items() if r.status in ("done", "cached") and r.hash
        }
        my_hashes = {nid: r.hash for nid, r in my_results.items()}
        identical = bool(ref_hashes) and all(my_hashes.get(nid) == h for nid, h in ref_hashes.items())
    return {
        "task_id": defn.id,
        "set": defn.set,
        "success": task_success(defn, nodes, identical),
        "identical_rerun": identical,
        "methods": methods_used(nodes),
        "reference_node": defn.node,
        "expected": defn.expected,
    }


@router.post("/export")
def export(req: ExportRequest | None = None) -> dict[str, Any]:
    store = _store()
    sessions = store.sessions()
    if req and req.participants:
        wanted = set(req.participants)
        sessions = [s for s in sessions if s.participant in wanted]
    if not sessions:
        raise HTTPException(status_code=404, detail="No study session to export yet.")
    directory = store.directory / "exports"
    paths = write_exports(sessions, directory)
    columns, rows = merged_rows(sessions)
    return {
        "directory": str(directory),
        "files": {name: str(path) for name, path in paths.items()},
        "columns": columns,
        "rows": rows,
        "merged_csv": (directory / "study_merged.csv").read_text(encoding="utf-8"),
    }


@router.post("/analysis")
def analysis(req: ExportRequest | None = None) -> dict[str, Any]:
    """The project that analyses the study itself (paired tests + Holm), with its R script."""
    store = _store()
    sessions = store.sessions()
    if req and req.participants:
        wanted = set(req.participants)
        sessions = [s for s in sessions if s.participant in wanted]
    if not sessions:
        raise HTTPException(status_code=404, detail="No study session to analyse yet.")
    out = build_analysis_project(sessions, store.directory / "exports")
    return {
        "directory": str(out["directory"]),
        "project_path": str(out["project_path"]),
        "r_path": str(out["r_path"]),
        "project": out["project"].model_dump(),
        "r_script": out["r_script"],
        "merged_csv": out["merged"].read_text(encoding="utf-8"),
    }
