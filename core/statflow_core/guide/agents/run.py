"""One multi-agent recommendation (ADR 0028): up to three rounds, then the Moderator's decision.

Round 1: StatFlow computes the profile, the plan, the Advisor's options and checks, and the rule findings
(the ledger); every active role posts its rules-based message; roles with a model add one message each.
After each round the Moderator decides; the debate stops when everyone who took a position agrees and
nothing is unresolved, when a round changes no position, or after round 3. In later rounds the Assumption
Checker reports the checks of plan variants that agents proposed with evidence (the Advisor evaluates them),
and the model roles answer the Moderator's open points. Apply is a validated change set, never applied here.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from statflow_core.advisor import knowledge
from statflow_core.advisor.engine import recommend
from statflow_core.advisor.pitfalls import check_workflow
from statflow_core.advisor.plan import Plan, plan_from_question
from statflow_core.graph import Workflow
from statflow_core.guide import assist
from statflow_core.guide.agents import roles as R
from statflow_core.guide.agents.ledger import Ledger, add_options, build_ledger
from statflow_core.guide.agents.model import Dropped, ModelAgent
from statflow_core.guide.agents.moderator import current, decide, plan_key
from statflow_core.guide.agents.schema import AgentMessage
from statflow_core.guide.changeset import ChangeSetValidator
from statflow_core.guide.privacy import PrivacyGuard
from statflow_core.guide.tools import GuideSession
from statflow_core.stats.report import Report


@dataclass
class Debate:
    question: str
    plan: dict[str, Any]
    roles: list[str]
    messages: list[AgentMessage] = field(default_factory=list)
    dropped: list[Dropped] = field(default_factory=list)
    card: dict[str, Any] = field(default_factory=dict)
    ledger: Ledger = field(default_factory=Ledger)
    rounds: int = 1
    max_rounds: int = 3
    stop_reason: str = ""  # consensus | no_change | max_rounds | rules_only | no_method
    rounds_log: list[dict[str, Any]] = field(default_factory=list)
    seconds: float = 0.0
    model_calls: int = 0
    mode: str = "rules"  # rules | model
    # per role: model calls, seconds spent waiting for the model, provider:model (speed measurements)
    agent_usage: dict[str, dict[str, Any]] = field(default_factory=dict)
    mode_note: str | None = None  # multi_off | ai_off: why only the rules spoke (set by the API, Stage 3)

    def to_dict(self, lang: str = "en") -> dict[str, Any]:
        return {
            "question": self.question,
            "plan": self.plan,
            "mode": self.mode,
            "mode_note": self.mode_note,
            "agents": self.agent_usage,
            "roles": [{"id": r, "name": R.name(r, lang)} for r in self.roles],
            "messages": [m.model_dump() | {"name": R.name(m.role, lang)} for m in self.messages],
            "dropped": [d.to_dict() for d in self.dropped],
            "card": self.card,
            "evidence": [f.to_dict() for f in self.ledger.facts.values()],
            "rounds": self.rounds,
            "max_rounds": self.max_rounds,
            "stop_reason": self.stop_reason,
            "rounds_log": self.rounds_log,
            "seconds": round(self.seconds, 2),
            "model_calls": self.model_calls,
        }


def rule_findings(session: GuideSession, plan: Plan, question: str, lang: str) -> list[dict[str, Any]]:
    """Facts for the Critical Reviewer, all computed: causal wording, small samples, uncorrected tests,
    unsound requests."""
    info = knowledge.pitfalls()
    out: list[dict[str, Any]] = []
    if plan.causal_words and plan.observational:
        out.append(
            {
                "id": "causal_language",
                "label": "causal wording on observational data",
                "value": {"word": plan.causal_words[0]},
            }
        )
    df, prof = session.table(), session.data_profile()
    threshold = int(info["small_sample"]["threshold"])
    if len(df) < threshold:
        out.append(
            {
                "id": "small_sample",
                "label": "rows below the small-sample threshold",
                "value": {"n": len(df), "threshold": threshold},
            }
        )
    elif plan.group and plan.group in df:
        counts = df[plan.group].dropna().astype("string").value_counts()
        if len(counts) and int(counts.min()) < threshold:
            out.append(
                {
                    "id": "small_group",
                    "label": "smallest group below the threshold",
                    "value": {"column": plan.group, "n": int(counts.min()), "threshold": threshold},
                }
            )
    wf = session.workflow
    if wf.get("nodes"):
        results = session.executor.run(Workflow.model_validate(wf), language=lang)
        for p in check_workflow(wf["nodes"], wf["edges"], results, question, plan):
            if p.id == "multiple_testing":
                k = len(p.nodes)
                out.append(
                    {
                        "id": "multiple_testing",
                        "label": p.label,
                        "value": {"k": k, "risk": round(100 * (1 - 0.95**k))},
                    }
                )
    bad = assist.unsound(session, question, lang)
    if bad is not None:
        out.append({"id": bad[0], "label": "unsound request", "value": bad[1]})
    _ = prof
    return out


def _node_reports(session: GuideSession, lang: str) -> dict[str, Report]:
    wf = session.workflow
    if not wf.get("nodes"):
        return {}
    results = session.executor.run(Workflow.model_validate(wf), language=lang)
    return {
        nid: rep
        for nid, res in results.items()
        if res.status in ("done", "cached")
        for rep in [next((v for v in res.outputs.values() if isinstance(v, Report)), None)]
        if rep is not None
    }


def _apply_change(session: GuideSession, method: dict[str, Any]) -> dict[str, Any] | None:
    """Apply = add the recommended node after the data, as a change set the user confirms."""
    if not method or not session.source_id:
        return None
    manifest = session.registry.get(method["node"]) if method["node"] in session.registry else None
    if manifest is None or not manifest.inputs:
        return None
    cs = {
        "intent": f"Add {method['name']}",
        "changes": [
            {
                "op": "add_node",
                "node": {
                    "type": method["node"],
                    "params": method["params"],
                    "inputs": [
                        {
                            "source": session.source_id,
                            "source_port": "table",
                            "target_port": manifest.inputs[0]["id"],
                        }
                    ],
                },
            }
        ],
    }
    out = ChangeSetValidator(session.executor).validate(session.workflow, cs)
    return out if out.get("valid") else None


def _positions(msgs: list[AgentMessage]) -> dict[str, tuple[Any, ...]]:
    """Each model role's current position: stance, method, plan changes and objection codes."""
    return {
        m.role: (
            m.stance,
            m.method,
            plan_key(m.plan_changes),
            tuple(sorted(o.code or o.text for o in m.objections)),
        )
        for m in current(msgs)
        if m.source == "model"
    }


def _pending_variants(msgs: list[AgentMessage], checked: set[str]) -> list[AgentMessage]:
    return [
        m
        for m in current(msgs)
        if m.plan_changes
        and m.evidence
        and m.stance in ("propose", "support")
        and plan_key(m.plan_changes) not in checked
    ]


def _variant_checks(
    msgs: list[AgentMessage],
    plan: Plan,
    ledger: Ledger,
    evaluate: Any,
    checked: set[str],
    lang: str,
    round_: int,
) -> list[AgentMessage]:
    """The Advisor evaluates each plan change proposed with evidence; the Assumption Checker reports it."""
    out: list[AgentMessage] = []
    for m in _pending_variants(msgs, checked):
        key = plan_key(m.plan_changes)
        checked.add(key)
        try:
            rec = evaluate(Plan.from_dict(plan.to_dict() | {c.field: c.value for c in m.plan_changes}))
        except (TypeError, ValueError):
            continue
        prefix = f"variant:{key}:"
        add_options(ledger, rec, prefix)
        out += R.assumption_checker(
            ledger, rec, lang, prefix=prefix, changes=list(m.plan_changes), round_=round_
        )
    return out


def _open_points(card: dict[str, Any], lang: str) -> dict[str, Any]:
    """What the model roles answer in the next round (no numbers beyond those already in the facts)."""
    method = card["method"]
    return {
        "leading_method": method["id"] if method else None,
        "supporters": method["supporters"] if method else [],
        "opposers": method["opposers"] if method else [],
        "agreement": card["agreement"],
        "unresolved": [{"role": u["role"], "text": u["text"]} for u in card["unresolved"]],
        "arguments_against": [a["text"] for a in card["arguments_against"]][:6],
    }


def prepare(
    session: GuideSession, question: str, language: str = "en", plan: Plan | None = None
) -> tuple[Plan, Any, Ledger, Any, Any]:
    """Plan, Advisor recommendation and evidence ledger for a question (no model involved)."""
    df, prof = session.table(), session.data_profile()
    plan = plan or session.plan or plan_from_question(question, prof)
    session.plan = plan
    rec = recommend(plan, df, prof)
    ledger = build_ledger(
        df,
        prof,
        plan,
        rec,
        question=question,
        rules=rule_findings(session, plan, question, language),
        node_reports=_node_reports(session, language),
    )
    return plan, rec, ledger, df, prof


def opening_messages(ledger: Ledger, plan: Plan, rec: Any, language: str) -> list[AgentMessage]:
    """Round 1's rules-based messages, in debate order (also the transcript an estimate measures)."""
    active = R.active_roles(ledger)
    msgs: list[AgentMessage] = []
    if "data_analyst" in active:
        msgs.append(R.data_analyst(ledger, plan, language))
    if "methodologist" in active:
        msgs.append(R.methodologist(ledger, rec, language))
    if "assumption_checker" in active:
        msgs += R.assumption_checker(ledger, rec, language)
    if "econometrician" in active:
        msgs.append(R.econometrician(ledger, language))
    if "critical_reviewer" in active:
        msgs.append(R.critical_reviewer(ledger, language))
    return msgs


def _record_speed(debate: Debate) -> None:
    """One speed measurement per model per debate (Stage 3 estimates read these back). Best-effort."""
    totals: dict[str, list[float]] = {}
    for usage in debate.agent_usage.values():
        calls, seconds = usage.get("calls", 0), usage.get("seconds", 0.0)
        if calls and seconds:
            slot = totals.setdefault(str(usage["model"]), [0.0, 0.0])
            slot[0] += float(seconds)
            slot[1] += float(calls)
    if not totals:
        return
    try:
        from statflow_core.guide.agents.config import record

        for key, (seconds, calls) in totals.items():
            record(key, seconds, int(calls))
    except OSError:
        pass  # a measurement must never break a debate


def run_debate(
    session: GuideSession,
    question: str,
    providers: dict[str, Any] | None = None,
    *,
    language: str = "en",
    guard: PrivacyGuard | None = None,
    plan: Plan | None = None,
    max_rounds: int = 3,
    on_event: Callable[[dict[str, Any]], None] | None = None,
    cancel: threading.Event | None = None,
    sharing: str = "metadata",
) -> Debate:
    """``providers`` maps role ids to a provider (one model may serve several roles); None = rules only.
    ``on_event`` receives each accepted message and each round as it ends; ``cancel`` stops the debate
    between agent turns (the card is then built from the messages so far and says so)."""
    emit = on_event or (lambda _e: None)
    started = time.perf_counter()
    providers = {
        r: p
        for r, p in (providers or {}).items()
        if p is not None and R.ROLES.get(r, None) and R.ROLES[r].uses_model
    }
    plan, rec, ledger, df, prof = prepare(session, question, language, plan)
    active = R.active_roles(ledger)
    debate = Debate(
        question,
        plan.to_dict(),
        active,
        ledger=ledger,
        mode="model" if providers else "rules",
        max_rounds=max(1, min(max_rounds, 3)),
    )

    msgs: list[AgentMessage] = opening_messages(ledger, plan, rec, language)

    names = R.NAMES.get(language, R.NAMES["en"])
    agents = {
        role: ModelAgent(
            role,
            providers[role],
            # one guard per role: roles may use different providers (local or cloud)
            guard or PrivacyGuard(getattr(providers[role], "leaves_machine", False), sharing),
            language,
        )
        for role in active
        if role in providers
    }
    evaluate = lambda p: recommend(p, df, prof)  # noqa: E731
    checked: set[str] = {"base"}
    position: dict[str, Any] | None = None
    for round_ in range(1, max(1, min(max_rounds, 3)) + 1):
        debate.rounds = round_
        before = _positions(msgs)
        if round_ == 1:
            for m in msgs:
                emit({"type": "message", "message": m.model_dump() | {"name": names.get(m.role, m.role)}})
        else:
            extra = _variant_checks(msgs, plan, ledger, evaluate, checked, language, round_)
            msgs += extra
            for m in extra:
                emit({"type": "message", "message": m.model_dump() | {"name": names.get(m.role, m.role)}})
        for role, agent in agents.items():
            if cancel is not None and cancel.is_set():
                break
            emit({"type": "thinking", "role": role, "name": names.get(role, role), "round": round_})
            msg = agent.act(ledger, msgs, round_, names, position)
            if msg is not None:
                msgs.append(msg)
                emit({"type": "message", "message": msg.model_dump() | {"name": names.get(role, role)}})
        card = decide(plan, rec, msgs, evaluate, language)
        debate.rounds_log.append(
            {
                "round": round_,
                "method": card["method"]["id"] if card["method"] else None,
                "agreement": card["agreement"],
                "unresolved": len(card["unresolved"]),
                "messages": sum(1 for m in msgs if m.round == round_),
            }
        )
        emit({"type": "round", **debate.rounds_log[-1]})
        if cancel is not None and cancel.is_set():
            debate.stop_reason = "cancelled"
            break
        pending = _pending_variants(msgs, checked)
        if card["method"] is None and not agents and not pending:
            debate.stop_reason = "no_method"
            break
        if card["agreement"] == "consensus" and not pending:
            debate.stop_reason = "consensus"
            break
        if not agents and not pending:
            debate.stop_reason = "rules_only"  # rules messages cannot change: another round adds nothing
            break
        if round_ > 1 and _positions(msgs) == before and not pending:
            debate.stop_reason = "no_change"
            break
        position = _open_points(card, language)
    else:
        debate.stop_reason = "max_rounds"
    for role, agent in agents.items():
        debate.model_calls += agent.calls
        debate.dropped += agent.dropped
        p = agent.provider
        debate.agent_usage[role] = {
            "calls": agent.calls,
            "seconds": round(agent.seconds, 2),
            "model": f"{getattr(p, 'name', '?')}:{getattr(p, 'model', '')}",
        }

    _record_speed(debate)
    debate.messages = msgs
    debate.card = decide(plan, rec, msgs, evaluate, language)
    debate.card["change_set"] = (
        _apply_change(session, debate.card["method"]) if debate.card["method"] else None
    )
    debate.seconds = time.perf_counter() - started
    return debate
