"""Multi-agent Method Advisor API (ADR 0028). Stage 1: one round; the decision is the Moderator's."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from statflow_core.advisor.plan import Plan
from statflow_core.graph import Executor, Workflow
from statflow_core.guide import settings as guide_settings
from statflow_core.guide.agents import run_debate
from statflow_core.guide.agents.roles import ROLES
from statflow_core.guide.privacy import SHARING_LEVELS, PrivacyGuard
from statflow_core.guide.providers import ProviderError, make_provider
from statflow_core.guide.tools import GuideSession

router = APIRouter(prefix="/api/agents", tags=["agents"])


class RecommendRequest(BaseModel):
    workflow: Workflow
    question: str = Field(min_length=1, max_length=2000)
    source_id: str | None = None
    language: str = "en"
    provider: str | None = None  # "off" = rules only; otherwise the saved provider (or this override)
    sharing: str = "metadata"
    plan: dict[str, Any] | None = None


@router.get("/roles")
def roles() -> dict[str, Any]:
    return {"roles": [{"id": r.id, "uses_model": r.uses_model, "always": r.always} for r in ROLES.values()]}


@router.post("/recommend")
def recommend_endpoint(req: RecommendRequest, request: Request) -> dict[str, Any]:
    if req.sharing not in SHARING_LEVELS:
        raise HTTPException(status_code=422, detail=f"sharing must be one of {', '.join(SHARING_LEVELS)}")
    cfg = guide_settings.load()
    if req.provider:
        cfg = {**cfg, "provider": req.provider}
    try:
        provider = make_provider(cfg)
    except ProviderError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    executor: Executor = request.app.state.executor
    session = GuideSession(
        executor.registry, executor, req.workflow.model_dump(), req.source_id, language=req.language
    )
    if session.source_id is None:
        raise HTTPException(status_code=422, detail="Load data first: the agents need a table to look at.")
    plan = None
    if req.plan:
        try:
            plan = Plan.from_dict(req.plan)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=f"Invalid plan: {exc}") from exc
    providers = (
        {r: provider for r, role in ROLES.items() if role.uses_model} if provider is not None else None
    )
    guard = (
        PrivacyGuard(getattr(provider, "leaves_machine", False), req.sharing)
        if provider is not None
        else None
    )
    debate = run_debate(session, req.question, providers, language=req.language, guard=guard, plan=plan)
    return debate.to_dict(req.language)
