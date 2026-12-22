"""Multi-agent Method Advisor API (ADR 0028): up to three rounds; the decision is the Moderator's."""

from __future__ import annotations

import queue
import threading
import uuid
from collections.abc import Iterator
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from statflow_core.advisor.plan import Plan
from statflow_core.api.guide import _TURNS, _sse
from statflow_core.graph import Executor, Workflow
from statflow_core.guide import hardware
from statflow_core.guide import providers as guide_providers
from statflow_core.guide import settings as guide_settings
from statflow_core.guide.agents import config as agent_config
from statflow_core.guide.agents import roles as agent_roles
from statflow_core.guide.agents import run_debate
from statflow_core.guide.agents.model import build_prompt
from statflow_core.guide.agents.roles import ROLES
from statflow_core.guide.agents.run import opening_messages, prepare
from statflow_core.guide.privacy import SHARING_LEVELS, PrivacyGuard
from statflow_core.guide.providers import ProviderError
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


class EstimateRequest(BaseModel):
    workflow: Workflow
    question: str = Field("", max_length=2000)
    language: str = "en"
    settings: dict[str, Any] | None = None  # unsaved overrides, for a preview ("what if rigorous?")


class AutoSetupRequest(BaseModel):
    preference: Literal["private", "balanced", "quality"] = "balanced"


def _measured_prompt(
    cfg: dict[str, Any], session: GuideSession, question: str, language: str
) -> tuple[int, bool] | None:
    """(tokens, econometrician_active) of one real model turn for this workflow and question, or None.

    Builds the Methodologist's round-1 prompt exactly as ``ModelAgent.act`` would; any failure (no data
    loaded yet, a node that cannot run) just falls back to a typical prompt in the estimate.
    """
    try:
        if session.source_id is None:
            return None
        plan, rec, ledger, _df, _prof = prepare(session, question, language)
        flagged = "econometrician" in agent_roles.active_roles(ledger)
        rs = agent_config.role_settings(cfg, "methodologist")
        kind = rs.get("provider", "off")
        leaves = kind in ("anthropic", "openai") and not str(rs.get("openai_url", "")).startswith(
            ("http://127.", "http://localhost")
        )
        names = agent_roles.NAMES.get(language, agent_roles.NAMES["en"])
        messages, system = build_prompt(
            "methodologist",
            PrivacyGuard(leaves, "metadata"),
            language,
            ledger,
            opening_messages(ledger, plan, rec, language),
            1,
            names,
        )
        chars = len(system) + sum(len(str(m.get("content", ""))) for m in messages)
        return max(1, chars // 4), flagged
    except Exception:  # an estimate must still answer when the prompt cannot be built
        return None


@router.post("/estimate")
def estimate_endpoint(req: EstimateRequest, request: Request) -> dict[str, Any]:
    """Time, calls, tokens and cost of one debate under (possibly unsaved) settings; saves nothing."""
    cfg = guide_settings.load()
    if req.settings:
        cfg = {**cfg, **{k: v for k, v in req.settings.items() if k in guide_settings.DEFAULTS}}
    executor: Executor = request.app.state.executor
    session = GuideSession(executor.registry, executor, req.workflow.model_dump(), language=req.language)
    measured_prompt = _measured_prompt(cfg, session, req.question, req.language)
    if measured_prompt is None:
        tokens, flagged, measured = 2000, False, False
    else:
        tokens, flagged = measured_prompt
        measured = True
    out = agent_config.estimate(cfg, hardware.detect(), tokens, flagged)
    out["prompt_tokens"] = tokens
    out["measured_prompt"] = measured
    return out


# The hosted coding agent suggested on low-RAM PCs (ADR 0029): nothing to install locally for the model.
HOSTED_CODING_AGENT = "opencode/deepseek-v4.1-flash-free"


@router.post("/auto-setup")
def auto_setup_endpoint(req: AutoSetupRequest) -> dict[str, Any]:
    """Suggested mode, preset and models from this PC's hardware and the user's preference; saves nothing."""
    cfg = guide_settings.load()
    recs = hardware.recommendations(cfg.get("ollama_url") or guide_providers.DEFAULT_OLLAMA_URL)
    hw = recs.get("hardware") or {}
    has_keys: dict[str, bool] = {
        name: guide_providers.get_key(name) is not None
        for name in ("anthropic", "openai")
        if name in guide_providers.KEYRING_USERS
    }
    # OpenCode signs in to hosted models itself: a hosted model id means cloud is ready
    model = str(cfg.get("opencode_model") or "")
    has_keys["opencode"] = bool(model) and not model.startswith(("ollama/", "lmstudio/"))
    out = agent_config.auto_setup(hw, req.preference, has_keys=has_keys, recommended=recs.get("recommended"))
    recommended = recs.get("recommended")
    if req.preference == "private":
        coding_agent = f"ollama/{recommended}" if recommended else ""
    else:
        coding_agent = HOSTED_CODING_AGENT
    return {
        **out,
        "hardware": {"ram": hw.get("ram"), "vram": hw.get("vram"), "cores": hw.get("cores")},
        "ollama_running": bool(recs.get("ollama_running")),
        "coding_agent": coding_agent,
    }


def _debate(
    req: RecommendRequest, request: Request, on_event: Any = None, cancel: Any = None
) -> dict[str, Any]:
    if req.sharing not in SHARING_LEVELS:
        raise HTTPException(status_code=422, detail=f"sharing must be one of {', '.join(SHARING_LEVELS)}")
    cfg = guide_settings.load()
    # An explicit provider override keeps its old meaning (that provider for every model role, "off" =
    # rules only); without one, the saved AI mode governs (Stage 3): off and single are rules-only debates,
    # multi lets the configured roles speak under the saved preset.
    explicit = req.provider is not None
    if explicit:
        cfg = {**cfg, "provider": req.provider}
    rounds = req.max_rounds
    providers: dict[str, Any] | None = None
    primary: Any = None
    try:
        if explicit:
            primary = guide_providers.make_provider(cfg)
            providers = (
                {r: primary for r, role in ROLES.items() if role.uses_model} if primary is not None else None
            )
        elif cfg.get("ai_mode", "single") == "multi":
            providers = agent_config.build_providers(cfg) or None
            preset = agent_config.PRESETS.get(
                cfg.get("agents_preset", "balanced"), agent_config.PRESETS["balanced"]
            )
            rounds = min(req.max_rounds, preset.rounds)
            if providers:
                primary = providers.get("methodologist") or next(iter(providers.values()))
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
    # one privacy guard per role (roles may use different providers); run_debate builds them from sharing
    debate = run_debate(
        session,
        req.question,
        providers,
        language=req.language,
        plan=plan,
        max_rounds=rounds,
        on_event=on_event,
        cancel=cancel,
        sharing=req.sharing,
    )
    if providers:
        debate.mode_note = None
    elif cfg.get("ai_mode", "single") == "single" and not (explicit and req.provider == "off"):
        debate.mode_note = "multi_off"
    else:
        debate.mode_note = "ai_off"
    out = debate.to_dict(req.language)
    out["provider"] = getattr(primary, "name", None) if primary is not None else None
    out["model"] = getattr(primary, "model", None) if primary is not None else None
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
