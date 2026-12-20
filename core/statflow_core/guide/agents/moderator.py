# ruff: noqa: E501  (translated sentences read better on one line)
"""The Moderator (ADR 0028): deterministic consensus over the agents' messages, gated by the Advisor.

A (plan, method) pair can win only if the Method Advisor recommends it as an option for that plan and none
of its checks is red. Among such pairs, the distinct roles that support it with evidence count, minus
those that oppose it with evidence; the Advisor's own recommendation counts as one more supporter and wins
ties. A plan change proposed by an agent is evaluated by the Advisor like the original plan, but only if
the message cites evidence. A vote alone never decides: without an accepted pair there is no recommendation.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from statflow_core.advisor.engine import MethodOption, Recommendation
from statflow_core.advisor.plan import Plan
from statflow_core.guide.agents.roles import name
from statflow_core.guide.agents.schema import AgentMessage

TEXT = {
    "en": {
        "chosen": "Recommended: {method}. {reason}",
        "variant": "This uses a changed plan ({changes}), supported by {roles}.",
        "none": "No recommendation: no method fits the plan and passes the checks. {problems}",
        "consensus": "All agents that took a position agree.",
        "disputed": "Not everyone agrees; see the unresolved points.",
    },
    "fr": {
        "chosen": "Recommandation : {method}. {reason}",
        "variant": "Avec un plan modifié ({changes}), soutenu par {roles}.",
        "none": "Pas de recommandation : aucune méthode ne convient au plan en passant les vérifications. {problems}",
        "consensus": "Tous les agents qui ont pris position sont d'accord.",
        "disputed": "Tout le monde n'est pas d'accord ; voir les points non résolus.",
    },
    "ar": {
        "chosen": "التوصية: {method}. {reason}",
        "variant": "بخطة معدّلة ({changes}) يؤيدها {roles}.",
        "none": "لا توصية: لا توجد طريقة تناسب الخطة وتجتاز الفحوص. {problems}",
        "consensus": "كل الوكلاء الذين أبدوا رأيًا متفقون.",
        "disputed": "ليس الجميع متفقين؛ انظر النقاط غير المحسومة.",
    },
}


def _t(lang: str, key: str, **kw: Any) -> str:
    return TEXT.get(lang, TEXT["en"])[key].format(**kw)


def plan_key(changes: list[Any]) -> str:
    return "base" if not changes else ";".join(sorted(f"{c.field}={c.value}" for c in changes))


@dataclass
class Candidate:
    key: str  # plan variant
    option: MethodOption
    changes: list[Any]
    supporters: set[str] = field(default_factory=set)
    opposers: set[str] = field(default_factory=set)

    @property
    def accepted(self) -> bool:
        return self.option.status != "red" and self.option.id != "unverified"

    @property
    def score(self) -> int:
        return len(self.supporters) - len(self.opposers) + (1 if self.option.recommended else 0)


def _matches(o: MethodOption, method: str | None) -> bool:
    return bool(method) and method in (o.id, o.node)


def current(messages: list[AgentMessage]) -> list[AgentMessage]:
    """The messages that count: rules messages all count (each states computed facts); a role's model
    messages are replaced by its latest one, so a later round can change a position or drop an objection."""
    latest: dict[str, int] = {}
    for i, m in enumerate(messages):
        if m.source == "model":
            latest[m.role] = i
    return [m for i, m in enumerate(messages) if m.source != "model" or latest[m.role] == i]


def decide(
    plan: Plan,
    base: Recommendation,
    messages: list[AgentMessage],
    evaluate: Callable[[Plan], Recommendation],
    lang: str = "en",
) -> dict[str, Any]:
    messages = current(messages)
    variants: dict[str, tuple[list[Any], Recommendation]] = {"base": ([], base)}
    for m in messages:
        if m.plan_changes and m.evidence and m.stance in ("propose", "support"):
            key = plan_key(m.plan_changes)
            if key not in variants:
                changed = plan.to_dict() | {c.field: c.value for c in m.plan_changes}
                try:
                    variants[key] = (list(m.plan_changes), evaluate(Plan.from_dict(changed)))
                except (TypeError, ValueError):
                    continue
    cands = [Candidate(k, o, ch) for k, (ch, rec) in variants.items() for o in rec.options]
    for m in messages:
        key = plan_key(m.plan_changes)
        for c in cands:
            same_plan = c.key == key or (not m.plan_changes and c.key == "base")
            if not same_plan:
                continue
            named = _matches(c.option, m.method) or (m.plan_changes and not m.method and c.option.recommended)
            if named and m.evidence and m.stance in ("propose", "support"):
                c.supporters.add(m.role)
            if named and m.evidence and m.stance == "oppose":
                c.opposers.add(m.role)
            if any(
                o.severity == "blocker" and o.target and _matches(c.option, o.target) for o in m.objections
            ):
                c.opposers.add(m.role)
    accepted = [c for c in cands if c.accepted]
    accepted.sort(key=lambda c: (c.score, c.option.recommended, c.key == "base"), reverse=True)
    chosen = accepted[0] if accepted else None

    warnings: dict[str, dict[str, Any]] = {}
    unresolved: list[dict[str, Any]] = []
    against: list[dict[str, Any]] = []
    for m in messages:
        for o in m.objections:
            target_is_chosen = (
                chosen is not None and o.target is not None and _matches(chosen.option, o.target)
            )
            if o.code and o.severity in ("warning", "blocker") and o.code != "failed_check":
                warnings.setdefault(o.code, {"code": o.code, "text": o.text, "role": m.role})
            if o.severity == "blocker" and (o.target is None or target_is_chosen):
                unresolved.append({"role": m.role, "text": o.text, "code": o.code})
            if target_is_chosen or (o.target is None and o.severity != "note"):
                against.append({"role": m.role, "text": o.text})
    for_args: list[dict[str, Any]] = []
    if chosen is not None:
        for m in messages:
            if m.role in chosen.supporters and (_matches(chosen.option, m.method) or m.plan_changes):
                for_args.append({"role": m.role, "text": m.claim, "evidence": m.evidence})
            if m.role in chosen.opposers:
                against.append({"role": m.role, "text": m.claim})
    # disagreement = opposing the chosen method, or proposing another one; supporting an alternative too is fine
    dissent = (
        set()
        if chosen is None
        else {
            m.role
            for m in messages
            if (m.stance == "oppose" and _matches(chosen.option, m.method))
            or (m.stance == "propose" and m.method and not _matches(chosen.option, m.method))
        }
        | chosen.opposers
    )
    agreement = "none" if chosen is None else ("consensus" if not dissent and not unresolved else "disputed")

    alternatives, seen = [], set()
    for c in sorted(cands, key=lambda c: (c.accepted, c.score), reverse=True):
        if (chosen is not None and c is chosen) or (c.key, c.option.id) in seen:
            continue
        seen.add((c.key, c.option.id))
        alternatives.append(
            {
                "id": c.option.id,
                "name": c.option.name,
                "node": c.option.node,
                "status": c.option.status,
                "verified": True,
                "plan": c.key,
                "supporters": sorted(c.supporters),
            }
        )
    known = {c.option.id for c in cands} | {c.option.node for c in cands}
    for m in messages:
        if m.method and m.method not in known and m.method not in {a["name"] for a in alternatives}:
            alternatives.append(
                {
                    "id": None,
                    "name": m.method,
                    "node": None,
                    "status": "grey",
                    "verified": False,
                    "plan": plan_key(m.plan_changes),
                    "supporters": [m.role],
                }
            )

    if chosen is None:
        summary = _t(lang, "none", problems=" ".join(base.problems))
        method = None
    else:
        opt = chosen.option
        summary = _t(lang, "chosen", method=opt.name, reason=opt.reason)
        if chosen.key != "base":
            summary += " " + _t(
                lang,
                "variant",
                changes=chosen.key.replace(";", ", "),
                roles=", ".join(name(r, lang) for r in sorted(chosen.supporters)) or "-",
            )
        summary += " " + _t(lang, agreement if agreement != "none" else "disputed")
        method = {
            "id": opt.id,
            "node": opt.node,
            "name": opt.name,
            "params": opt.params,
            "status": opt.status,
            "reason": opt.reason,
            "plan": chosen.key,
            "plan_changes": [c.model_dump() for c in chosen.changes],
            "supporters": sorted(chosen.supporters),
            "opposers": sorted(chosen.opposers),
        }
    return {
        "summary": summary,
        "method": method,
        "checks": [
            {k: c.get(k) for k in ("id", "label", "status", "detail")}
            for c in (chosen.option.checks if chosen else [])
        ],
        "alternatives": alternatives,
        "arguments_for": for_args,
        "arguments_against": against,
        "unresolved": unresolved,
        "warnings": list(warnings.values()),
        "agreement": agreement,
    }
