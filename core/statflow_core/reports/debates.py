# ruff: noqa: E501  (translated sentences read better on one line)
"""Report appendix: the multi-agent method debates the user kept (ADR 0028).

Each debate is shown as it happened: the question, the Moderator's card, how it ended, then every message
with its role, round, source and the evidence it cited. Model messages are labelled as AI-generated.
Nothing is recomputed here: the debate record is the one the user saw.
"""

from __future__ import annotations

from typing import Any

from statflow_core.reports.document import Block

TEXT: dict[str, dict[str, Any]] = {
    "en": {
        "title": "Method decisions (multi-agent debate)",
        "intro": "Specialised agents discussed the choice of method; StatFlow computed every fact they cite and the Method Advisor had the final word. Messages marked “AI” were written by a language model and checked against the computed facts.",
        "question": "Question: {q}",
        "how": "{rounds} round(s); ended because {reason}. Agents: {roles}. {model}",
        "model": "Model: {model}.",
        "rules": "Rules only (no language model).",
        "warnings": "Warnings: {items}",
        "unresolved": "Unresolved: {items}",
        "line": "Round {round} · {name} ({source}, {stance}{method}): {claim}",
        "evidence": " [evidence: {refs}]",
        "ai": "AI",
        "rules_src": "rules",
        "dropped": "Rejected messages: {n} (did not pass the checks).",
        "reasons": {
            "consensus": "everyone who took a position agreed",
            "no_change": "a round changed no position",
            "max_rounds": "the round limit was reached",
            "rules_only": "the rules agents had said everything",
            "no_method": "no method fits the plan and passes the checks",
            "cancelled": "it was stopped by the user",
        },
    },
    "fr": {
        "title": "Choix de la méthode (débat multi-agents)",
        "intro": "Des agents spécialisés ont discuté du choix de la méthode ; StatFlow a calculé chaque fait cité et le Conseiller de méthode a eu le dernier mot. Les messages marqués « IA » ont été écrits par un modèle de langage et vérifiés par rapport aux faits calculés.",
        "question": "Question : {q}",
        "how": "{rounds} tour(s) ; fin car {reason}. Agents : {roles}. {model}",
        "model": "Modèle : {model}.",
        "rules": "Règles seules (sans modèle de langage).",
        "warnings": "Avertissements : {items}",
        "unresolved": "Points non résolus : {items}",
        "line": "Tour {round} · {name} ({source}, {stance}{method}) : {claim}",
        "evidence": " [preuves : {refs}]",
        "ai": "IA",
        "rules_src": "règles",
        "dropped": "Messages rejetés : {n} (vérifications non passées).",
        "reasons": {
            "consensus": "tous ceux qui ont pris position étaient d'accord",
            "no_change": "un tour n'a changé aucune position",
            "max_rounds": "la limite de tours a été atteinte",
            "rules_only": "les agents à règles avaient tout dit",
            "no_method": "aucune méthode ne convient au plan en passant les vérifications",
            "cancelled": "l'utilisateur l'a arrêté",
        },
    },
    "ar": {
        "title": "اختيار الطريقة (نقاش متعدد الوكلاء)",
        "intro": "ناقش وكلاء متخصصون اختيار الطريقة؛ حسب StatFlow كل حقيقة استشهدوا بها، وكانت الكلمة الأخيرة لمستشار الطرق. الرسائل المعلّمة «ذكاء اصطناعي» كتبها نموذج لغوي وتم التحقق منها مقابل الحقائق المحسوبة.",
        "question": "السؤال: {q}",
        "how": "{rounds} جولة؛ انتهى لأن {reason}. الوكلاء: {roles}. {model}",
        "model": "النموذج: {model}.",
        "rules": "قواعد فقط (بدون نموذج لغوي).",
        "warnings": "تحذيرات: {items}",
        "unresolved": "نقاط غير محسومة: {items}",
        "line": "الجولة {round} · {name} ({source}، {stance}{method}): {claim}",
        "evidence": " [الأدلة: {refs}]",
        "ai": "ذكاء اصطناعي",
        "rules_src": "قواعد",
        "dropped": "رسائل مرفوضة: {n} (لم تجتز الفحوص).",
        "reasons": {
            "consensus": "اتفق كل من أبدى رأيًا",
            "no_change": "جولة لم تغيّر أي موقف",
            "max_rounds": "بلغ عدد الجولات حده",
            "rules_only": "قال وكلاء القواعد كل شيء",
            "no_method": "لا توجد طريقة تناسب الخطة وتجتاز الفحوص",
            "cancelled": "أوقفه المستخدم",
        },
    },
}


def has_model_messages(debates: list[dict[str, Any]]) -> bool:
    return any(m.get("source") == "model" for d in debates for m in d.get("messages") or [])


def blocks(debates: list[dict[str, Any]], lang: str) -> list[Block]:
    t = TEXT.get(lang, TEXT["en"])
    debates = [d for d in debates if isinstance(d, dict) and d.get("card")]
    if not debates:
        return []
    out = [Block("heading", t["title"], 2), Block("paragraph", t["intro"], style="muted")]
    for d in debates:
        card = d["card"]
        reason = t["reasons"].get(str(d.get("stop_reason") or ""), str(d.get("stop_reason") or "-"))
        model = t["model"].format(model=d["model"]) if d.get("model") else t["rules"]
        roles = ", ".join(str(r.get("name") or r.get("id")) for r in d.get("roles") or [])
        out += [
            Block("heading", t["question"].format(q=d.get("question", "")), 3),
            Block("paragraph", str(card.get("summary", "")), style="answer"),
            Block(
                "paragraph",
                t["how"].format(rounds=d.get("rounds", 1), reason=reason, roles=roles, model=model),
                style="muted",
            ),
        ]
        if card.get("warnings"):
            out.append(
                Block("paragraph", t["warnings"].format(items="; ".join(w["text"] for w in card["warnings"])))
            )
        if card.get("unresolved"):
            out.append(
                Block(
                    "paragraph",
                    t["unresolved"].format(items="; ".join(u["text"] for u in card["unresolved"])),
                )
            )
        lines = []
        for m in d.get("messages") or []:
            line = t["line"].format(
                round=m.get("round", 1),
                name=m.get("name") or m.get("role"),
                source=t["ai"] if m.get("source") == "model" else t["rules_src"],
                stance=m.get("stance", ""),
                method=f" {m['method']}" if m.get("method") else "",
                claim=m.get("claim", ""),
            )
            if m.get("evidence"):
                line += t["evidence"].format(refs=", ".join(m["evidence"]))
            lines.append(line)
        out.append(Block("bullets", items=lines, style="steps"))
        if d.get("dropped"):
            out.append(Block("paragraph", t["dropped"].format(n=len(d["dropped"])), style="muted"))
    return out
