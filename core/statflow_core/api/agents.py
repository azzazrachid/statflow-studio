"""Multi-agent Method Advisor API (ADR 0028): up to three rounds; the decision is the Moderator's."""

from __future__ import annotations

import queue
import threading
import uuid
from collections.abc import Iterator
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from statflow_core.advisor.plan import Plan
from statflow_core.api.guide import _TURNS, _sse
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
    max_rounds: int = Field(3, ge=1, le=3)
    turn_id: str | None = None


@router.get("/roles")
def roles() -> dict[str, Any]:
    return {"roles": [{"id": r.id, "uses_model": r.uses_model, "always": r.always} for r in ROLES.values()]}


def _debate(
    req: RecommendRequest, request: Request, on_event: Any = None, cancel: Any = None
) -> dict[str, Any]:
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
    debate = run_debate(
        session,
        req.question,
        providers,
        language=req.language,
        guard=guard,
        plan=plan,
        max_rounds=req.max_rounds,
        on_event=on_event,
        cancel=cancel,
    )
    out = debate.to_dict(req.language)
    out["provider"] = getattr(provider, "name", None) if provider is not None else None
    out["model"] = getattr(provider, "model", None) if provider is not None else None
    return out


@router.post("/recommend")
def recommend_endpoint(req: RecommendRequest, request: Request) -> dict[str, Any]:
    return _debate(req, request)


@router.post("/recommend/stream")
def recommend_stream(req: RecommendRequest, request: Request) -> StreamingResponse:
    """The same debate as server-sent events: ``message`` (an accepted message), ``thinking`` (a model role is
    writing), ``round`` (a round ended), then ``done``; cancel with ``POST /api/guide/cancel``."""
    turn_id = req.turn_id or uuid.uuid4().hex
    cancel = threading.Event()
    _TURNS[turn_id] = cancel
    events: queue.Queue[dict[str, Any] | None] = queue.Queue()

    def work() -> None:
        try:
            events.put({"type": "done", "result": _debate(req, request, events.put, cancel)})
        except HTTPException as exc:
            events.put({"type": "error", "message": str(exc.detail)})
        except Exception as exc:  # never leave the interface waiting
            events.put({"type": "error", "message": f"The debate stopped: {exc}"})
        finally:
            events.put(None)
            _TURNS.pop(turn_id, None)

    threading.Thread(target=work, daemon=True, name=f"agents-{turn_id[:8]}").start()

    def stream() -> Iterator[bytes]:
        yield _sse({"type": "start", "turn_id": turn_id})
        while True:
            try:
                event = events.get(timeout=15)
            except queue.Empty:
                yield b": keep-alive\n\n"
                continue
            if event is None:
                return
            yield _sse(event)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
