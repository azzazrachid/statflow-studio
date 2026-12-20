"""The Flow Guide turn: question → tools → plan card (→ run → grounded explanation).

With AI off the Guide is fully deterministic: rules-engine plan, recommended method, template text.
With a model, the model drives the same tools; its final text goes through the number-grounding
validator (regenerate once, then fall back to the deterministic text). The rules engine has the final
word: methods it does not recommend are marked "unverified".
"""

from __future__ import annotations

import inspect
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from statflow_core.advisor.engine import verify
from statflow_core.advisor.plan import plan_from_question
from statflow_core.guide.budget import fit
from statflow_core.guide.grounding import Interception, allowed_numbers, log_interception, validate
from statflow_core.guide.interact import Prepared, extend_suggestion, prepare
from statflow_core.guide.interact import _t as interact_text
from statflow_core.guide.modes import JsonToolAdapter, remember
from statflow_core.guide.privacy import DATA_RULE, PrivacyGuard
from statflow_core.guide.providers import Cancelled, Provider, ProviderError, check_cancel
from statflow_core.guide.tools import ANALYSIS_CATEGORIES, TOOLS, GuideSession, ToolError

MAX_STEPS = 12
LANGUAGE_NAMES = {"en": "English", "fr": "French", "ar": "Arabic"}

TEXT = {
    "en": {
        "suggest": "I suggest {method}. {reason}",
        "chart": "I also add a chart to look at the data.",
        "approve": "Check the plan card and press Run when it looks right.",
        "unclear": "I could not turn the question into a plan. {problems} Choose the variables in the plan card.",
        "no_data": "Open a data file or the sample data first; then ask your question again.",
        "observational": "The data look observational: results will show associations, not causes.",
        "ai_failed": "The AI model was not available ({error}); this plan comes from StatFlow's rules.",
        "stopped": "Stopped. Nothing was changed.",
        "questionnaire": "I found these scales: {scales}. I check how reliable each scale is, "
        "compute one score per scale and describe the scores.",
        "dimensions": "I also look for the dimensions behind all the items (factor analysis).",
        "reverse": "Reversed first because they go against the other items of their scale: {items} "
        "(check the questionnaire wording).",
    },
    "fr": {
        "suggest": "Je propose : {method}. {reason}",
        "chart": "J'ajoute aussi un graphique pour regarder les données.",
        "approve": "Vérifiez la carte du plan puis appuyez sur Exécuter.",
        "unclear": "Je n'ai pas pu transformer la question en plan. {problems} Choisissez les variables dans la carte.",
        "no_data": "Ouvrez d'abord un fichier ou les données d'exemple, puis reposez votre question.",
        "observational": "Les données semblent observationnelles : les résultats montreront des associations, pas des causes.",
        "ai_failed": "Le modèle d'IA n'était pas disponible ({error}) ; ce plan vient des règles de StatFlow.",
        "stopped": "Arrêté. Rien n'a été modifié.",
        "questionnaire": "J'ai trouvé ces échelles : {scales}. Je vérifie la fiabilité de chaque échelle, "
        "je calcule un score par échelle et je décris les scores.",
        "dimensions": "Je cherche aussi les dimensions derrière l'ensemble des items (analyse factorielle).",
        "reverse": "Inversés d'abord car ils vont à l'inverse des autres items de leur échelle : {items} "
        "(vérifiez la formulation du questionnaire).",
    },
    "ar": {
        "suggest": "أقترح: {method}. {reason}",
        "chart": "أضيف أيضاً رسماً بيانياً للنظر في البيانات.",
        "approve": "راجع بطاقة الخطة ثم اضغط تشغيل.",
        "unclear": "لم أتمكن من تحويل السؤال إلى خطة. {problems} اختر المتغيرات في بطاقة الخطة.",
        "no_data": "افتح ملف بيانات أو البيانات التجريبية أولاً ثم أعد طرح سؤالك.",
        "observational": "تبدو البيانات رصدية: ستُظهر النتائج ارتباطات لا أسباباً.",
        "ai_failed": "لم يكن نموذج الذكاء الاصطناعي متاحاً ({error})؛ هذه الخطة من قواعد StatFlow.",
        "stopped": "توقف. لم يُغيَّر أي شيء.",
        "questionnaire": "وجدت هذه المقاييس: {scales}. أتحقق من ثبات كل مقياس، وأحسب درجة لكل مقياس، "
        "وأصف الدرجات.",
        "dimensions": "أبحث أيضاً عن الأبعاد الكامنة وراء جميع البنود (التحليل العاملي).",
        "reverse": "عُكست أولاً لأنها تسير عكس بقية بنود مقياسها: {items} (تحقق من صياغة الاستبيان).",
    },
}

SYSTEM = """You are the Flow Guide inside StatFlow Studio, a visual statistics app for non-experts.
You act only through the tools. Work in this order: profile_data, propose_plan, recommend_methods,
add_node (the recommended node type with its parameters; add its chart too when one is suggested),
run_workflow. If run_workflow says waiting_for_approval, stop and briefly tell the user what the plan
does and why. If results exist, call explain_result and explain them.
Rules:
- Never write a number that did not come from a tool result or the user's question. Prefer words.
- Always use recommend_methods before adding an analysis node; do not invent methods.
- You see metadata and summaries only, never raw rows. Do not ask for rows.
- When the data are observational, say that results show associations, not causes.
- Mention the effect size when explaining a result.
- To change nodes already on the canvas, call get_node, then propose_changes (the user reviews a diff
  card). Never use set_parameters or add_node for that. Change only the nodes the user referred to; if the
  same change could apply to other nodes, ask first. Do not propose changes the user did not ask for.
- Answer in {language}, in at most four short sentences, plain words, no markdown tables."""


NODE_TOOLS = {"get_workflow", "get_node", "propose_changes", "explain_result"}
NODE_SYSTEM = """You are the assistant inside StatFlow Studio, a visual statistics app. The user is talking about
nodes already on the canvas. You act only through the tools.
- To change a node: call propose_changes with the exact parameter ids and option ids listed with the
  question (call get_node if they are not listed). For a colour, pass the colour name the user wrote. The user reviews a diff card; never say a
  change is done.
- Change only the nodes the user referred to. If the request is unclear, ask one short question.
- To explain a result: call explain_result and quote numbers only from it.
- Never write a number that did not come from a tool result or the user's message.
- Answer in {language}, in at most three short sentences, plain words."""


def _settings_line(session: GuideSession, node_id: str) -> str:
    """Parameter ids, types and options of a referenced node, from its manifest (trusted text only).

    Small local models invent parameter ids; with these listed they propose valid changes. Current values
    are given for numbers, booleans and options only: free text typed by the user stays out of the prompt.
    """
    node = next((n for n in session.workflow["nodes"] if n["id"] == node_id), None)
    if node is None or node["type"] not in session.registry:
        return ""
    params = node.get("params") or {}
    parts = []
    for spec in session.registry.get(node["type"]).parameters:
        kind = spec.get("type", "")
        item = f"{spec['id']} ({kind}"
        if spec.get("options"):
            item += ": " + "|".join(str(o) for o in spec["options"])
        if spec.get("min") is not None or spec.get("max") is not None:
            item += f", {spec.get('min', '')}..{spec.get('max', '')}"
        value = params.get(spec["id"], spec.get("default"))
        if kind in ("number", "integer", "boolean", "enum", "color") and value is not None:
            item += f", now {value}"
        parts.append(item + ")")
    safe = re.sub(r"[^\w.-]", "", node_id)[:60]
    return f"\n- Settings of {safe}: " + "; ".join(parts)[:1500] + "."


@dataclass
class GuideOutcome:
    provider: str
    model: str
    message: str
    session: GuideSession
    grounding: dict[str, Any] = field(default_factory=dict)
    note: str = ""
    latency_ms: float = 0.0
    mode: str = "tools"  # tools | json | parser | off
    error: dict[str, str] | None = None
    privacy: dict[str, Any] = field(default_factory=dict)
    budget: dict[str, Any] = field(default_factory=dict)
    # node interaction (Stage 5): references, change_set, clarify, command, unparsed
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        s = self.session
        return self.extra | {
            "provider": self.provider,
            "model": self.model,
            "message": self.message,
            "note": self.note,
            "plan": s.plan.to_dict() if s.plan else None,
            "recommendation": s.recommendation,
            "actions": s.actions,
            "workflow": s.workflow,
            "trace": s.trace,
            "needs_approval": bool(s.actions) and not s.ran,
            "ran": s.ran,
            "grounding": self.grounding,
            "pitfalls": s.pitfalls(),
            "latency_ms": round(self.latency_ms),
            "mode": self.mode,
            "error": self.error,
            "privacy": self.privacy,
            "budget": self.budget,
        }


def _t(lang: str, key: str, **kw: Any) -> str:
    return TEXT.get(lang, TEXT["en"])[key].format(**kw)


# ----------------------------------------------------------------------------- deterministic path
def deterministic(
    session: GuideSession,
    question: str,
    lang: str = "en",
    plan: dict[str, Any] | None = None,
    method: str | None = None,
) -> str:
    """AI off: rules-engine plan → recommended method (+ chart) → plan card. Returns the message.

    ``plan`` is a plan the user edited on the plan card; ``method`` a node type they picked among the
    options. Both still go through the rules engine.
    """
    session.question = question
    try:
        session.tool_profile_data()
    except ToolError:
        return _t(lang, "no_data")
    if plan is None:
        plan = session.tool_propose_plan(question)["plan"]
    if not plan.get("goal"):
        return _t(lang, "unclear", problems="")
    if plan.get("goal") == "questionnaire":
        return _questionnaire(session, plan, lang)
    rec = session.call("recommend_methods", {"plan": plan})
    options = rec.get("options") or []
    if "error" in rec or not options:
        problems = " ".join(rec.get("problems") or [rec.get("error", "")]).strip()
        return _t(lang, "unclear", problems=problems)
    best = next((o for o in options if o["node"] == method), options[0])
    session.call("add_node", {"type": best["node"], "params": best["params"]})
    parts = [_t(lang, "suggest", method=best["name"], reason=best["reason"])]
    chart = best.get("chart")
    if chart and chart.get("node"):
        added = session.call("add_node", {"type": chart["node"], "params": chart.get("params") or {}})
        if "error" not in added:
            parts.append(_t(lang, "chart"))
    if session.plan is not None and session.plan.observational and session.plan.goal not in ("describe",):
        parts.append(_t(lang, "observational"))
    session.call("run_workflow", {})
    if not session.ran:
        parts.append(_t(lang, "approve"))
    return " ".join(parts)


def _questionnaire(session: GuideSession, plan: dict[str, Any], lang: str) -> str:
    """Raw questionnaire → reversed items → reliability per scale → dimensions → scale scores → description."""
    rec = session.call("recommend_methods", {"plan": plan})
    options = rec.get("options") or []
    if "error" in rec or not options:
        problems = " ".join(rec.get("problems") or [rec.get("error", "")]).strip()
        return _t(lang, "unclear", problems=problems)
    scales = {k: v for k, v in (session.plan.scales if session.plan else {}).items() if len(v) >= 2}
    parts = [_t(lang, "questionnaire", scales=", ".join(f"{k} ({', '.join(v)})" for k, v in scales.items()))]
    base = session.source_id
    for o in options:
        if o["node"] == "survey.reverse_items":
            base = session.call("add_node", {"type": o["node"], "params": o["params"]}).get("node_id", base)
            parts.append(_t(lang, "reverse", items=", ".join(o["params"]["items"])))
    for o in options:
        if o["node"] in ("survey.reliability", "survey.efa"):
            session.call("add_node", {"type": o["node"], "params": o["params"], "connect_from": base})
            if o["node"] == "survey.efa":
                parts.append(_t(lang, "dimensions"))
    chain = base
    names: list[str] = []
    for name, items in scales.items():
        col = f"{name}_score"
        added = session.call(
            "add_node",
            {"type": "survey.scale_score", "params": {"items": items, "name": col}, "connect_from": chain},
        )
        if "node_id" in added:
            chain, names = added["node_id"], [*names, col]
    if names:
        session.call(
            "add_node", {"type": "explore.describe", "params": {"columns": names}, "connect_from": chain}
        )
    session.call("run_workflow", {})
    if not session.ran:
        parts.append(_t(lang, "approve"))
    return " ".join(parts)


def explain_deterministic(session: GuideSession, level: str = "standard") -> str:
    """Grounded by construction: the nodes' own template text."""
    texts = []
    for nid, res in session.results.items():
        node = next((n for n in session.workflow["nodes"] if n["id"] == nid), None)
        if node is None or res.status not in ("done", "cached"):
            continue
        if session._category(node["type"]) not in ("stats", "survey"):
            continue
        try:
            out = session.tool_explain_result(nid, level)
        except ToolError:
            continue
        texts.append(" ".join(x for x in (out["answer"], out["explanation"]) if x))
    return "\n\n".join(texts)


# ----------------------------------------------------------------------------- model path
def _mark_unverified(session: GuideSession) -> None:
    """The rules engine has the final word on methods the model chose."""
    plan = session.plan
    if plan is None and session.question and session.source_id:
        try:
            plan = plan_from_question(session.question, session.data_profile())
        except ToolError:
            plan = None
    for act in session.actions:
        if act["op"] != "add_node":
            continue
        node = act["node"]
        if session._category(node["type"]) not in ANALYSIS_CATEGORIES - {"explore"} or "unverified" in node:
            continue
        ok = plan is not None and verify(node["type"], node.get("params", {}), plan, session.table()).verified
        if not ok:
            node["unverified"] = True
            live = next(n for n in session.workflow["nodes"] if n["id"] == node["id"])
            live["unverified"] = True


class GroundedStream:
    """Streams the model's text sentence by sentence, each sentence only after its numbers are checked
    against StatFlow's results: a sentence with an unknown number stops the stream (the final, checked
    message replaces it), so no ungrounded number is ever shown (brief §3.4, §11)."""

    BOUNDARY = re.compile(r"(?<=[.!?؟…:])\s+|\n+")

    def __init__(self, emit: Callable[[dict[str, Any]], None], allowed: Callable[[], set[float]]) -> None:
        self.emit = emit
        self.allowed = allowed
        self.buffer = ""
        self.sent = ""
        self.blocked = False

    def feed(self, piece: str) -> None:
        if self.blocked:
            return
        self.buffer += piece
        while not self.blocked:
            match = self.BOUNDARY.search(self.buffer)
            if not match:
                break
            sentence, self.buffer = self.buffer[: match.end()], self.buffer[match.end() :]
            self._release(sentence)

    def _release(self, sentence: str) -> None:
        if not sentence.strip():
            self.sent += sentence
            return
        if not validate(sentence, self.allowed()).ok:
            self.blocked = True
            return
        self.sent += sentence
        self.emit({"type": "delta", "text": sentence})

    def flush(self) -> None:
        if not self.blocked and self.buffer:
            self._release(self.buffer)
        self.buffer = ""

    def reset(self) -> None:
        if self.sent:
            self.emit({"type": "reset"})
        self.sent, self.buffer, self.blocked = "", "", False


SAMPLE_TOOL = {
    "name": "sample_rows",
    "description": "A few rows of the data (allowed by the user's sharing level). Personal columns may be "
    "masked. Use only when metadata is not enough.",
    "input_schema": {
        "type": "object",
        "properties": {"n": {"type": "integer", "minimum": 1}},
        "required": [],
        "additionalProperties": False,
    },
}


def _accepts(fn: Any, name: str) -> bool:
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return name in params or any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values())


def _quiet(session: GuideSession) -> dict[str, Any]:
    return {
        "checked": 0,
        "ungrounded_before": [],
        "ungrounded_after": [],
        "regenerated": False,
        "fallback": False,
    }


def run_turn(
    session: GuideSession,
    question: str,
    provider: Provider | None,
    lang: str = "en",
    level: str = "standard",
    plan: dict[str, Any] | None = None,
    method: str | None = None,
    *,
    history: list[dict[str, Any]] | None = None,
    on_event: Callable[[dict[str, Any]], None] | None = None,
    cancel: threading.Event | None = None,
    guard: PrivacyGuard | None = None,
    mode: str = "tools",
    window: int | None = None,
    temperatures: tuple[float, float] = (0.0, 0.3),
    context_node: str | None = None,
    use_parser: bool = True,
) -> GuideOutcome:
    start = time.perf_counter()
    emit = on_event or (lambda _e: None)
    prep: Prepared | None = None
    if plan is None and method is None:
        prep = prepare(
            session,
            question,
            lang,
            context_node=context_node,
            has_model=provider is not None and mode != "parser",
            use_parser=use_parser,
        )
        if prep.message is not None:  # answered without a model: a question back, a command, a parsed edit
            out = GuideOutcome(
                "off" if provider is None else provider.name,
                "rules" if provider is None else provider.model,
                prep.message,
                session,
                _quiet(session),
                latency_ms=(time.perf_counter() - start) * 1000,
            )
            out.mode = "parser" if prep.change_set else ("off" if provider is None else mode)
            out.extra = prep.extra()
            return out
        if prep.question:
            question = prep.question
    if provider is None or mode == "parser" or plan is not None or method is not None:
        # an edited plan card is rebuilt by the rules engine, never re-interpreted by a model
        message = deterministic(session, question, lang, plan, method)
        if session.ran:
            message = (message + "\n\n" + explain_deterministic(session, level)).strip()
        out = GuideOutcome(
            "off", "rules", message, session, _quiet(session), latency_ms=(time.perf_counter() - start) * 1000
        )
        out.mode = "parser" if provider is not None and mode == "parser" else "off"
        return out

    guard = guard or PrivacyGuard(leaves_machine=getattr(provider, "leaves_machine", True))
    session.question = question
    try:
        profile_cols = [c.to_dict() for c in session.data_profile().columns] if session.source_id else []
    except ToolError:
        profile_cols = []  # the model's profile_data call reports the problem
    guard.learn_columns(profile_cols)
    tools = TOOLS + ([SAMPLE_TOOL] if guard.row_limit and session.source_id else [])
    system = SYSTEM.format(language=LANGUAGE_NAMES.get(lang, "English")) + "\n" + DATA_RULE
    if prep is not None and (prep.resolution.nodes or prep.unparsed) and not prep.question:
        # a turn about nodes already on the canvas: only the node tools, so small models do not start
        # planning a new analysis instead of editing
        tools = [t for t in TOOLS if t["name"] in NODE_TOOLS]
        system = NODE_SYSTEM.format(language=LANGUAGE_NAMES.get(lang, "English")) + "\n" + DATA_RULE
    if guard.row_limit:
        system = system.replace(
            "- You see metadata and summaries only, never raw rows. Do not ask for rows.\n",
            f"- You may call sample_rows (at most {guard.row_limit} rows) if metadata is not enough.\n",
        )
    settings_note = ""
    if prep is not None and prep.resolution.nodes:
        named = []
        for nid in prep.resolution.nodes[:12]:
            ntype = next((n["type"] for n in session.workflow["nodes"] if n["id"] == nid), "")
            named.append(f"{re.sub(r'[^\w.-]', '', nid)[:60]} ({re.sub(r'[^\w.-]', '', ntype)[:80]})")
        system += "\n- The user referred to these nodes: " + ", ".join(named) + "."
        settings_note = "".join(_settings_line(session, nid) for nid in prep.resolution.nodes[:3])
    node = next((n for n in session.workflow["nodes"] if n["id"] == context_node), None)
    if node is not None:
        safe = re.sub(r"[^\w.-]", "", f"{node['id']}")[:60]  # ids reach the system prompt: no free text
        kind = re.sub(r"[^\w.-]", "", f"{node['type']}")[:80]
        system += (
            f"\n- The user has selected the node '{safe}' ({kind}) on the canvas; questions like 'this' or "
            "'here' refer to it. Refer to nodes by their id so the user can click them."
        )
    messages: list[dict[str, Any]] = []
    for h in (history or [])[-20:]:
        if h.get("role") in ("user", "assistant") and str(h.get("content") or "").strip():
            messages.append({"role": h["role"], "content": guard.text(str(h["content"])), "history": True})
    content = guard.text(question)
    if settings_note:
        # after the question, not in the system prompt: small local models then call the tools reliably
        content += "\n\n(For reference, from StatFlow:" + settings_note.replace("\n-", "") + ")"
    messages.append({"role": "user", "content": content})
    seen: list[Any] = [question]

    def allowed() -> set[float]:
        return allowed_numbers(*seen, profile_cols)

    active: Any = JsonToolAdapter(provider) if mode == "json" else provider
    temperature = temperatures[0]
    budget: dict[str, Any] = {}
    text = ""
    nudged = False
    try:
        for _ in range(MAX_STEPS):
            check_cancel(cancel)
            stream = GroundedStream(emit, allowed)
            fitted, budget = fit(system, messages, tools, window)
            kwargs: dict[str, Any] = {}
            if _accepts(active.chat, "on_text"):
                kwargs = {"on_text": stream.feed, "cancel": cancel, "temperature": temperature}
            try:
                reply = active.chat(system, fitted, tools, **kwargs)
            except ProviderError as exc:
                if exc.code != "no_tools" or mode != "tools":
                    raise
                remember(provider, tools=False)  # the server rejected tools: ask for JSON instead
                mode, active = "json", JsonToolAdapter(provider)
                emit({"type": "mode", "mode": "json"})
                reply = active.chat(system, fitted, tools, **kwargs)
            if not reply.tool_calls and not reply.text.strip() and not nudged:
                # small local models sometimes return nothing at all: ask once more, plainly
                nudged = True
                nudge = {
                    "role": "user",
                    "content": "Please answer by calling one of the tools.",
                    "history": False,
                }
                fitted = [*fitted, nudge]
                reply = active.chat(system, fitted, tools, **kwargs)
            stream.flush()
            messages.append(
                {
                    "role": "assistant",
                    "content": reply.text,
                    "tool_calls": reply.tool_calls,
                    "native": reply.native,
                }
            )
            if not reply.tool_calls:
                text = reply.text
                break
            stream.reset()
            for call in reply.tool_calls:
                check_cancel(cancel)
                emit({"type": "step", "tool": call["name"]})
                args = call.get("args") or {}
                if call["name"] == "sample_rows" and guard.row_limit:
                    n = max(1, min(int(args.get("n") or guard.row_limit), guard.row_limit))
                    rows = [
                        {str(k): v for k, v in r.items()} for r in session.table().head(n).to_dict("records")
                    ]
                    result: dict[str, Any] = {"rows": guard.rows(rows), "n": len(rows)}
                else:
                    result = session.call(call["name"], args)
                if call["name"] == "explain_result":
                    temperature = temperatures[1]  # explanations may be phrased more freely
                seen.append(result)
                messages.append(
                    {
                        "role": "tool",
                        "id": call["id"],
                        "name": call["name"],
                        "content": guard.tool_content(call["name"], result),
                        "is_error": "error" in result,
                    }
                )
        else:
            text = messages[-1].get("content", "") if messages[-1]["role"] == "assistant" else ""
    except Cancelled:
        fresh = GuideSession(
            session.registry,
            session.executor,
            session.workflow_original,
            session.source_id,
            auto_approve=session.auto_approve,
            language=session.language,
        )
        out = GuideOutcome(
            provider.name,
            provider.model,
            "",
            fresh,
            _quiet(fresh),
            note=_t(lang, "stopped"),
            latency_ms=(time.perf_counter() - start) * 1000,
        )
        out.mode, out.error = mode, {"code": "cancelled", "message": _t(lang, "stopped"), "fix": ""}
        out.extra = (prep.extra() if prep else {}) | {"change_set": None}
        return out
    except ProviderError as exc:
        fresh = GuideSession(
            session.registry,
            session.executor,
            session.workflow_original,
            session.source_id,
            auto_approve=session.auto_approve,
            language=session.language,
        )
        edit = prepare(fresh, question, lang, context_node=context_node, has_model=False) if prep else None
        message = edit.message if edit and edit.message else deterministic(fresh, question, lang)
        failed = _quiet(fresh)
        failed["fallback"] = True
        out = GuideOutcome(
            "off",
            "rules",
            message,
            fresh,
            failed,
            note=_t(lang, "ai_failed", error=str(exc)),
            latency_ms=(time.perf_counter() - start) * 1000,
        )
        out.mode, out.error, out.privacy = mode, exc.to_dict(), guard.report.to_dict()
        out.extra = edit.extra() if edit else (prep.extra() if prep else {})
        return out

    _mark_unverified(session)
    if session.ran:
        seen.extend(r.outputs for r in session.results.values())
    allowed_set = allowed()
    first = validate(text, allowed_set)
    grounding: dict[str, Any] = {
        "checked": first.checked,
        "ungrounded_before": first.ungrounded,
        "ungrounded_after": [],
        "regenerated": False,
        "fallback": False,
    }
    if not first.ok:
        log_interception(
            Interception(provider.name, provider.model, question, text, first.ungrounded, "regenerated")
        )
        grounding["regenerated"] = True
        messages.append(
            {
                "role": "user",
                "content": (
                    "These numbers do not come from StatFlow results: "
                    + ", ".join(first.ungrounded)
                    + ". Rewrite your last answer without them; quote only numbers from tool results."
                ),
            }
        )
        try:
            fitted, budget = fit(system, messages, tools, window)
            retry = active.chat(system, fitted, tools)
            text = retry.text
        except ProviderError:
            text = ""
        second = validate(text, allowed_set)
        grounding["ungrounded_after"] = second.ungrounded
        if not second.ok or not text.strip():
            log_interception(
                Interception(provider.name, provider.model, question, text, second.ungrounded, "fallback")
            )
            grounding["fallback"] = True
            text = (
                explain_deterministic(session, level) if session.ran else _fallback_plan_text(session, lang)
            )
    change_set = None
    if session.change_set is not None:
        change_set = {**session.change_set, "actor": "ai"}
        change_set["extend"] = extend_suggestion(session, change_set)
        # models tend to say "has been changed"; nothing is applied before the user presses Apply
        text = interact_text(lang, "proposed")
    if not text.strip():
        text = explain_deterministic(session, level) if session.ran else _fallback_plan_text(session, lang)
    out = GuideOutcome(
        provider.name,
        provider.model,
        text,
        session,
        grounding,
        latency_ms=(time.perf_counter() - start) * 1000,
    )
    out.mode, out.privacy, out.budget = mode, guard.report.to_dict(), budget
    out.extra = (prep.extra() if prep else {}) | {"change_set": change_set}
    return out


def _fallback_plan_text(session: GuideSession, lang: str) -> str:
    rec = session.recommendation or {}
    best = next(iter(rec.get("options") or []), None)
    if best is None:
        return _t(lang, "unclear", problems=" ".join(rec.get("problems") or []))
    return " ".join([_t(lang, "suggest", method=best["name"], reason=best["reason"]), _t(lang, "approve")])
