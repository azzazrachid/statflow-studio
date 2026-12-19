"""Flow Guide endpoints: ask, approve-and-explain, settings, key storage (OS keychain)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from statflow_core.graph import Executor, Workflow
from statflow_core.guide import providers
from statflow_core.guide import settings as guide_settings
from statflow_core.guide.agent import explain_deterministic, run_turn
from statflow_core.guide.providers import ProviderError, make_provider
from statflow_core.guide.tools import GuideSession, draft_story

router = APIRouter(prefix="/api/guide")


class AskRequest(BaseModel):
    workflow: Workflow
    question: str = Field(min_length=1)
    source_id: str | None = None
    language: str = "en"
    level: str = "standard"
    provider: str | None = None  # override the saved provider for this call ("off" for the rules only)
    plan: dict[str, Any] | None = None  # a plan edited on the plan card
    method: str | None = None  # a method (node type) chosen among the options


class ExplainRequest(BaseModel):
    workflow: Workflow
    question: str = ""
    plan: dict[str, Any] | None = None
    source_id: str | None = None
    level: str = "standard"
    language: str = "en"


class KeyRequest(BaseModel):
    key: str = Field(min_length=10)


def _session(
    request: Request, workflow: Workflow, source_id: str | None, auto: bool, language: str = "en"
) -> GuideSession:
    executor: Executor = request.app.state.executor
    return GuideSession(
        executor.registry, executor, workflow.model_dump(), source_id, auto_approve=auto, language=language
    )


@router.post("/ask")
def ask(req: AskRequest, request: Request) -> dict[str, Any]:
    cfg = guide_settings.load()
    if req.provider:
        cfg = {**cfg, "provider": req.provider}
    note = ""
    try:
        provider = make_provider(cfg)
    except ProviderError as exc:
        provider, note = None, str(exc)
    session = _session(request, req.workflow, req.source_id, bool(cfg["auto_approve"]), req.language)
    outcome = run_turn(session, req.question, provider, req.language, req.level, req.plan, req.method)
    out = outcome.to_dict()
    if note and not out["note"]:
        out["note"] = note
    return out


@router.post("/explain")
def explain(req: ExplainRequest, request: Request) -> dict[str, Any]:
    """After the user approved and ran the plan: grounded explanation, story draft and pitfalls."""
    from statflow_core.advisor.plan import Plan

    session = _session(request, req.workflow, req.source_id, True, req.language)
    session.question = req.question
    if req.plan:
        try:
            session.plan = Plan.from_dict(req.plan)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=f"Invalid plan: {exc}") from exc
    session.execute()
    return {
        "message": explain_deterministic(session, req.level),
        "story": draft_story(session) if session.source_id else [],
        "pitfalls": session.pitfalls(),
    }


@router.get("/settings")
def get_settings() -> dict[str, Any]:
    return {**guide_settings.load(), "has_key": providers.get_key() is not None}


@router.put("/settings")
def put_settings(changes: dict[str, Any]) -> dict[str, Any]:
    try:
        saved = guide_settings.save(changes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {**saved, "has_key": providers.get_key() is not None}


@router.put("/key")
def put_key(req: KeyRequest) -> dict[str, Any]:
    try:
        providers.set_key(req.key.strip())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"The OS keychain refused the key: {exc}") from exc
    return {"has_key": True}


@router.delete("/key")
def delete_key() -> dict[str, Any]:
    providers.delete_key()
    return {"has_key": providers.get_key() is not None}


@router.get("/ollama/models")
def ollama_models(url: str | None = None) -> dict[str, Any]:
    cfg = guide_settings.load()
    try:
        names = providers.OllamaProvider("", url or cfg["ollama_url"]).models()
    except ProviderError as exc:
        return {"available": False, "models": [], "detail": str(exc)}
    return {"available": True, "models": names}
