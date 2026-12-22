"""Assistant endpoints: ask (plain or streamed), approve-and-explain, providers (status, capabilities,
models), settings, keys in the OS keychain, local-model hardware hints and downloads."""

from __future__ import annotations

import json
import queue
import threading
import uuid
from collections.abc import Iterator
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from statflow_core.graph import Executor, Workflow
from statflow_core.guide import hardware, modes, providers
from statflow_core.guide import settings as guide_settings
from statflow_core.guide.agent import explain_deterministic, run_turn
from statflow_core.guide.privacy import SHARING_LEVELS, PrivacyGuard
from statflow_core.guide.providers import ProviderError, make_provider
from statflow_core.guide.tools import GuideSession, draft_story

router = APIRouter(prefix="/api/guide")
KeyProvider = Literal["anthropic", "openai"]
_TURNS: dict[str, threading.Event] = {}
_PULLS: dict[str, threading.Event] = {}


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=20000)


class AskRequest(BaseModel):
    workflow: Workflow
    question: str = Field(min_length=1)
    source_id: str | None = None
    language: str = "en"
    level: str = "standard"
    provider: str | None = None  # override the saved provider for this call ("off" for the rules only)
    plan: dict[str, Any] | None = None  # a plan edited on the plan card
    method: str | None = None  # a method (node type) chosen among the options
    history: list[Turn] = Field(default_factory=list, max_length=200)  # earlier turns, text only
    sharing: str = "metadata"  # metadata | sample | full (chosen per project in the interface)
    turn_id: str | None = None  # lets the interface stop this turn
    context_node: str | None = None  # the node selected on the canvas (shared selection)


class ExplainRequest(BaseModel):
    workflow: Workflow
    question: str = ""
    plan: dict[str, Any] | None = None
    source_id: str | None = None
    level: str = "standard"
    language: str = "en"


class KeyRequest(BaseModel):
    key: str = Field(min_length=10)
    provider: KeyProvider = "anthropic"


class DraftRequest(BaseModel):
    workflow: Workflow
    section: str = "discussion"  # intro | results | discussion
    question: str = ""
    language: str = "en"
    provider: str | None = None
    sharing: str = "metadata"
    source_id: str | None = None


class BuildRequest(BaseModel):
    workflow: Workflow
    question: str = Field(max_length=2000)
    source_id: str | None = None
    language: str = "en"


class CancelRequest(BaseModel):
    turn_id: str


class PullRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    url: str | None = None


def _session(
    request: Request, workflow: Workflow, source_id: str | None, auto: bool, language: str = "en"
) -> GuideSession:
    executor: Executor = request.app.state.executor
    return GuideSession(
        executor.registry, executor, workflow.model_dump(), source_id, auto_approve=auto, language=language
    )


def _config(override: str | None) -> dict[str, Any]:
    cfg = guide_settings.load()
    return {**cfg, "provider": override} if override else cfg


def _turn(req: AskRequest, request: Request, on_event: Any = None, cancel: Any = None) -> dict[str, Any]:
    if req.sharing not in SHARING_LEVELS:
        raise HTTPException(status_code=422, detail=f"sharing must be one of {', '.join(SHARING_LEVELS)}")
    cfg = _config(req.provider)
    note, error = "", None
    try:
        provider = make_provider(cfg)
    except ProviderError as exc:
        provider, note, error = None, str(exc), exc.to_dict()
    mode = modes.choose_mode(provider, cfg.get("tool_mode", "auto"))
    window = modes.capabilities(provider).get("context_window") if provider is not None else None
    guard = PrivacyGuard(getattr(provider, "leaves_machine", False), req.sharing)
    session = _session(request, req.workflow, req.source_id, bool(cfg["auto_approve"]), req.language)
    outcome = run_turn(
        session,
        req.question,
        provider,
        req.language,
        req.level,
        req.plan,
        req.method,
        history=[t.model_dump() for t in req.history],
        on_event=on_event,
        cancel=cancel,
        guard=guard,
        mode=mode,
        window=window,
        temperatures=(float(cfg["temperature_actions"]), float(cfg["temperature_explain"])),
        context_node=req.context_node,
    )
    out = outcome.to_dict()
    if note and not out["note"]:
        out["note"] = note
    if error and not out.get("error"):
        out["error"] = error
    return out


@router.post("/ask")
def ask(req: AskRequest, request: Request) -> dict[str, Any]:
    return _turn(req, request)


@router.post("/build")
def build_workflow(req: BuildRequest, request: Request) -> dict[str, Any]:
    """A whole workflow for a research goal, as one change set the interface shows for confirmation.

    No model is needed: the plan parser and the Advisor's rules design it (a model is never asked here).
    """
    from statflow_core.guide.build import design
    from statflow_core.guide.tools import ToolError

    session = _session(request, req.workflow, req.source_id, False, req.language)
    try:
        return design(session, req.question, req.language)
    except ToolError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _sse(event: dict[str, Any]) -> bytes:
    return f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n".encode()


@router.post("/ask/stream")
def ask_stream(req: AskRequest, request: Request) -> StreamingResponse:
    """The same turn as ``/ask``, as server-sent events: ``step`` (a tool is used), ``delta`` (checked text),
    ``reset`` (discard streamed text), ``mode``, then ``done`` with the authoritative message."""
    turn_id = req.turn_id or uuid.uuid4().hex
    cancel = threading.Event()
    _TURNS[turn_id] = cancel
    events: queue.Queue[dict[str, Any] | None] = queue.Queue()

    def work() -> None:
        try:
            events.put({"type": "done", "result": _turn(req, request, events.put, cancel)})
        except HTTPException as exc:
            events.put({"type": "error", "message": str(exc.detail)})
        except Exception as exc:  # never leave the interface waiting
            events.put({"type": "error", "message": f"The assistant stopped: {exc}"})
        finally:
            events.put(None)
            _TURNS.pop(turn_id, None)

    threading.Thread(target=work, daemon=True, name=f"guide-{turn_id[:8]}").start()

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


@router.post("/cancel")
def cancel_turn(req: CancelRequest) -> dict[str, Any]:
    event = _TURNS.get(req.turn_id) or _PULLS.get(req.turn_id)
    if event is not None:
        event.set()
    return {"cancelled": event is not None}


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


@router.post("/draft")
def draft(req: DraftRequest, request: Request) -> dict[str, Any]:
    """Drafting help for a report section: grounded numbers only, always returned as a draft."""
    from statflow_core.guide.draft import SECTIONS, draft_section

    if req.section not in SECTIONS:
        raise HTTPException(status_code=422, detail=f"section must be one of {', '.join(SECTIONS)}")
    if req.sharing not in SHARING_LEVELS:
        raise HTTPException(status_code=422, detail=f"sharing must be one of {', '.join(SHARING_LEVELS)}")
    try:
        provider = make_provider(_config(req.provider))
    except ProviderError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if provider is None:
        raise HTTPException(status_code=409, detail="Drafting needs a model: choose one in AI settings.")
    session = _session(request, req.workflow, req.source_id, False, req.language)
    session.question = req.question
    guard = PrivacyGuard(getattr(provider, "leaves_machine", False), req.sharing)
    try:
        return draft_section(session, req.section, provider, req.language, guard)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


# ----------------------------------------------------------------------------- providers
@router.get("/provider/status")
def provider_status(provider: str | None = None, refresh: bool = False) -> dict[str, Any]:
    """Status dot, context window, tool and structured-output badges and the active mode."""
    cfg = _config(provider)
    kind = cfg["provider"]
    base: dict[str, Any] = {"provider": kind, "model": None, "leaves_machine": False}
    if kind == "off":
        return {**base, "status": "off", "mode": "off", "capabilities": {}}
    try:
        p = make_provider(cfg)
    except ProviderError as exc:
        return {**base, "status": "offline", "mode": "parser", "capabilities": {}, "error": exc.to_dict()}
    if refresh:
        modes.forget(p)
    health = p.health()
    caps = modes.capabilities(p) if health["status"] != "offline" else {}
    mode = modes.choose_mode(p, cfg.get("tool_mode", "auto")) if caps else "parser"
    return {
        **base,
        "model": p.model,
        "leaves_machine": bool(getattr(p, "leaves_machine", True)),
        "status": health["status"],
        "latency_ms": health.get("latency_ms"),
        "detail": health.get("detail"),
        "code": health.get("code"),
        "capabilities": caps,
        "mode": mode,
    }


@router.get("/models")
def list_models(provider: str, url: str | None = None) -> dict[str, Any]:
    cfg = _config(provider)
    if url:
        cfg = {**cfg, f"{provider}_url": url}
    try:
        p = make_provider(cfg)
        names = p.list_models() if p is not None else []
    except ProviderError as exc:
        return {"available": False, "models": [], "detail": str(exc), "error": exc.to_dict()}
    return {"available": True, "models": names}


@router.get("/ollama/models")
def ollama_models(url: str | None = None) -> dict[str, Any]:
    return list_models("ollama", url)


# ----------------------------------------------------------------------------- settings and keys
def _keys() -> dict[str, bool]:
    return {name: providers.get_key(name) is not None for name in providers.KEYRING_USERS}


def _with_keys(cfg: dict[str, Any]) -> dict[str, Any]:
    keys = _keys()
    return {**cfg, "has_key": keys["anthropic"], "has_keys": keys}


@router.get("/settings")
def get_settings() -> dict[str, Any]:
    return _with_keys(guide_settings.load())


@router.put("/settings")
def put_settings(changes: dict[str, Any]) -> dict[str, Any]:
    try:
        saved = guide_settings.save(changes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _with_keys(saved)


@router.put("/key")
def put_key(req: KeyRequest) -> dict[str, Any]:
    try:
        providers.set_key(req.key.strip(), req.provider)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"The OS keychain refused the key: {exc}") from exc
    modes.forget_all()
    return {"has_key": True, "has_keys": _keys()}


@router.delete("/key")
def delete_key(provider: KeyProvider = "anthropic") -> dict[str, Any]:
    providers.delete_key(provider)
    modes.forget_all()
    keys = _keys()
    return {"has_key": keys[provider], "has_keys": keys}


# ----------------------------------------------------------------------------- local models
@router.get("/hardware")
def get_hardware(online: bool = True) -> dict[str, Any]:
    return hardware.recommendations(guide_settings.load()["ollama_url"], online=online)


@router.get("/ollama/size")
def ollama_size(name: str) -> dict[str, Any]:
    try:
        size = hardware.registry_size(name)
    except ProviderError as exc:
        raise HTTPException(status_code=404 if exc.code == "model_missing" else 502, detail=str(exc)) from exc
    return {"name": name, "size": size, "fits": hardware.fits(size, hardware.detect())}


@router.post("/ollama/pull")
def ollama_pull(req: PullRequest) -> StreamingResponse:
    """Download a model the user confirmed (after seeing its size), with progress events."""
    pull_id = uuid.uuid4().hex
    cancel = threading.Event()
    _PULLS[pull_id] = cancel
    url = req.url or guide_settings.load()["ollama_url"]

    def stream() -> Iterator[bytes]:
        yield _sse({"status": "start", "turn_id": pull_id})
        try:
            for event in hardware.pull(req.name, url, cancel):
                yield _sse(event)
        finally:
            _PULLS.pop(pull_id, None)
            modes.forget_all()

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
