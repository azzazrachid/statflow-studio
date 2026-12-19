"""The Flow Guide turn: question → tools → plan card (→ run → grounded explanation).

With AI off the Guide is fully deterministic: rules-engine plan, recommended method, template text.
With a model, the model drives the same tools; its final text goes through the number-grounding
validator (regenerate once, then fall back to the deterministic text). The rules engine has the final
word: methods it does not recommend are marked "unverified".
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from statflow_core.advisor.engine import verify
from statflow_core.advisor.plan import plan_from_question
from statflow_core.guide.grounding import Interception, allowed_numbers, log_interception, validate
from statflow_core.guide.providers import Provider, ProviderError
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
- Answer in {language}, in at most four short sentences, plain words, no markdown tables."""


@dataclass
class GuideOutcome:
    provider: str
    model: str
    message: str
    session: GuideSession
    grounding: dict[str, Any] = field(default_factory=dict)
    note: str = ""
    latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        s = self.session
        return {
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


def run_turn(
    session: GuideSession,
    question: str,
    provider: Provider | None,
    lang: str = "en",
    level: str = "standard",
    plan: dict[str, Any] | None = None,
    method: str | None = None,
) -> GuideOutcome:
    start = time.perf_counter()
    if provider is None or plan is not None or method is not None:
        # an edited plan card is rebuilt by the rules engine, never re-interpreted by a model
        message = deterministic(session, question, lang, plan, method)
        if session.ran:
            message = (message + "\n\n" + explain_deterministic(session, level)).strip()
        return GuideOutcome(
            "off",
            "rules",
            message,
            session,
            {
                "checked": 0,
                "ungrounded_before": [],
                "ungrounded_after": [],
                "regenerated": False,
                "fallback": False,
            },
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    session.question = question
    messages: list[dict[str, Any]] = [{"role": "user", "content": question}]
    seen: list[Any] = [question]
    system = SYSTEM.format(language=LANGUAGE_NAMES.get(lang, "English"))
    text = ""
    try:
        for _ in range(MAX_STEPS):
            reply = provider.chat(system, messages, TOOLS)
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
            for call in reply.tool_calls:
                result = session.call(call["name"], call.get("args") or {})
                seen.append(result)
                messages.append(
                    {
                        "role": "tool",
                        "id": call["id"],
                        "name": call["name"],
                        "content": json.dumps(result, ensure_ascii=False, default=str),
                        "is_error": "error" in result,
                    }
                )
        else:
            text = messages[-1].get("content", "") if messages[-1]["role"] == "assistant" else ""
    except ProviderError as exc:
        fresh = GuideSession(
            session.registry,
            session.executor,
            session.workflow_original,
            session.source_id,
            auto_approve=session.auto_approve,
            language=session.language,
        )
        message = deterministic(fresh, question, lang)
        return GuideOutcome(
            "off",
            "rules",
            message,
            fresh,
            {
                "checked": 0,
                "ungrounded_before": [],
                "ungrounded_after": [],
                "regenerated": False,
                "fallback": True,
            },
            note=_t(lang, "ai_failed", error=str(exc)),
            latency_ms=(time.perf_counter() - start) * 1000,
        )

    _mark_unverified(session)
    if session.ran:
        seen.extend(r.outputs for r in session.results.values())
    allowed = allowed_numbers(
        *seen, [c.to_dict() for c in session.data_profile().columns] if session.source_id else []
    )
    first = validate(text, allowed)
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
            retry = provider.chat(system, messages, TOOLS)
            text = retry.text
        except ProviderError:
            text = ""
        second = validate(text, allowed)
        grounding["ungrounded_after"] = second.ungrounded
        if not second.ok or not text.strip():
            log_interception(
                Interception(provider.name, provider.model, question, text, second.ungrounded, "fallback")
            )
            grounding["fallback"] = True
            text = (
                explain_deterministic(session, level) if session.ran else _fallback_plan_text(session, lang)
            )
    if not text.strip():
        text = explain_deterministic(session, level) if session.ran else _fallback_plan_text(session, lang)
    return GuideOutcome(
        provider.name,
        provider.model,
        text,
        session,
        grounding,
        latency_ms=(time.perf_counter() - start) * 1000,
    )


def _fallback_plan_text(session: GuideSession, lang: str) -> str:
    rec = session.recommendation or {}
    best = next(iter(rec.get("options") or []), None)
    if best is None:
        return _t(lang, "unclear", problems=" ".join(rec.get("problems") or []))
    return " ".join([_t(lang, "suggest", method=best["name"], reason=best["reason"]), _t(lang, "approve")])
