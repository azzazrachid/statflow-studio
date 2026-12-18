"""Guidance endpoints: data profile, question → plan, Method Advisor, Pitfall guardian, glossary."""

from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from statflow_core.advisor import knowledge
from statflow_core.advisor.engine import recommend
from statflow_core.advisor.pitfalls import check_workflow
from statflow_core.advisor.plan import Plan, plan_from_question
from statflow_core.advisor.profile import profile
from statflow_core.graph import Executor, Workflow, WorkflowError

router = APIRouter(prefix="/api")


class SourceRequest(BaseModel):
    workflow: Workflow
    node_id: str
    port: str | None = None


class PlanRequest(SourceRequest):
    question: str


class RecommendRequest(SourceRequest):
    plan: dict[str, Any]


class PitfallRequest(BaseModel):
    workflow: Workflow
    question: str = ""
    plan: dict[str, Any] | None = None


def _executor(request: Request) -> Executor:
    executor: Executor = request.app.state.executor
    return executor


def table_of(executor: Executor, workflow: Workflow, node_id: str, port: str | None = None) -> pd.DataFrame:
    """The table produced by ``node_id`` (runs only what is needed; cached results are reused)."""
    try:
        results = executor.run(workflow, [node_id])
    except (WorkflowError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
    res = results.get(node_id)
    if res is None or res.status not in ("done", "cached"):
        msg = res.error.get("message", "") if res is not None and res.error else ""
        msg = msg or "The data step has no result yet."
        raise HTTPException(status_code=409, detail=msg)
    outputs = res.outputs or {}
    if port and isinstance(outputs.get(port), pd.DataFrame):
        return outputs[port]
    table = next((v for v in outputs.values() if isinstance(v, pd.DataFrame)), None)
    if table is None:
        raise HTTPException(status_code=409, detail="This node does not produce a data table.")
    return table


def _plan(d: dict[str, Any]) -> Plan:
    try:
        return Plan.from_dict(d)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid plan: {exc}") from exc


@router.get("/knowledge/glossary")
def glossary(lang: str = "en") -> dict[str, Any]:
    return {"language": lang if lang in knowledge.LANGUAGES else "en", "terms": knowledge.glossary(lang)}


@router.get("/knowledge/goals")
def goals() -> dict[str, Any]:
    return knowledge.goals()


@router.post("/advisor/profile")
def advisor_profile(req: SourceRequest, request: Request) -> dict[str, Any]:
    return profile(table_of(_executor(request), req.workflow, req.node_id, req.port)).to_dict()


@router.post("/advisor/plan")
def advisor_plan(req: PlanRequest, request: Request) -> dict[str, Any]:
    df = table_of(_executor(request), req.workflow, req.node_id, req.port)
    prof = profile(df)
    plan = plan_from_question(req.question, prof)
    rec = recommend(plan, df, prof) if plan.goal else None
    return {
        "plan": plan.to_dict(),
        "profile": prof.to_dict(),
        "recommendation": rec.to_dict() if rec else None,
    }


@router.post("/advisor/recommend")
def advisor_recommend(req: RecommendRequest, request: Request) -> dict[str, Any]:
    df = table_of(_executor(request), req.workflow, req.node_id, req.port)
    return recommend(_plan(req.plan), df).to_dict()


@router.post("/advisor/pitfalls")
def advisor_pitfalls(req: PitfallRequest, request: Request) -> dict[str, Any]:
    executor = _executor(request)
    try:
        results = executor.run(req.workflow)
    except (WorkflowError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
    wf = req.workflow.model_dump()
    plan = _plan(req.plan) if req.plan else None
    found = check_workflow(wf["nodes"], wf["edges"], results, req.question, plan)
    return {"pitfalls": [p.to_dict() for p in found]}
