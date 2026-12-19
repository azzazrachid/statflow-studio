"""StatFlow Academy endpoints: missions and checks on the user's workflow (ADR 0019)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from statflow_core.academy import evaluate, localise, mission, missions
from statflow_core.graph import Executor, Workflow, WorkflowError

router = APIRouter(prefix="/api/academy")


class CheckRequest(BaseModel):
    mission_id: str
    workflow: Workflow


@router.get("/missions")
def list_missions(language: str = "en") -> list[dict[str, Any]]:
    return [localise(m, language) for m in missions()]


@router.post("/check")
def check(req: CheckRequest, request: Request) -> dict[str, Any]:
    try:
        m = mission(req.mission_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Unknown mission.") from exc
    executor: Executor = request.app.state.executor
    try:
        results = executor.run(req.workflow) if req.workflow.nodes else {}
    except (WorkflowError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
    return {"mission_id": m["id"], "steps": evaluate(m, req.workflow.model_dump(), results)}
