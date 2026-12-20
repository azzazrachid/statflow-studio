"""One multi-agent recommendation (ADR 0028), Stage 1: a single round, then the Moderator's decision.

Order: StatFlow computes the profile, the plan, the Advisor's options and checks, and the rule findings
(the ledger); every active role posts its rules-based message; roles with a model then add one model
message each; the Moderator decides. Apply is offered as a validated change set, never applied here.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from statflow_core.advisor import knowledge
from statflow_core.advisor.engine import recommend
from statflow_core.advisor.pitfalls import check_workflow
from statflow_core.advisor.plan import Plan, plan_from_question
from statflow_core.graph import Workflow
from statflow_core.guide import assist
from statflow_core.guide.agents import roles as R
from statflow_core.guide.agents.ledger import Ledger, build_ledger
from statflow_core.guide.agents.model import Dropped, ModelAgent
from statflow_core.guide.agents.moderator import decide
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
    seconds: float = 0.0
    model_calls: int = 0
    mode: str = "rules"  # rules | model

    def to_dict(self, lang: str = "en") -> dict[str, Any]:
        return {
            "question": self.question,
            "plan": self.plan,
            "mode": self.mode,
            "roles": [{"id": r, "name": R.name(r, lang)} for r in self.roles],
            "messages": [m.model_dump() | {"name": R.name(m.role, lang)} for m in self.messages],
            "dropped": [d.to_dict() for d in self.dropped],
            "card": self.card,
            "evidence": [f.to_dict() for f in self.ledger.facts.values()],
            "rounds": self.rounds,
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


def run_debate(
    session: GuideSession,
    question: str,
    providers: dict[str, Any] | None = None,
    *,
    language: str = "en",
    guard: PrivacyGuard | None = None,
    plan: Plan | None = None,
) -> Debate:
    """``providers`` maps role ids to a provider (one model may serve several roles); None = rules only."""
    started = time.perf_counter()
    providers = {
        r: p
        for r, p in (providers or {}).items()
        if p is not None and R.ROLES.get(r, None) and R.ROLES[r].uses_model
    }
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
    active = R.active_roles(ledger)
    debate = Debate(question, plan.to_dict(), active, ledger=ledger, mode="model" if providers else "rules")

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

    names = R.NAMES.get(language, R.NAMES["en"])
    for role in active:
        provider = providers.get(role)
        if provider is None:
            continue
        agent = ModelAgent(
            role,
            provider,
            guard or PrivacyGuard(getattr(provider, "leaves_machine", False), "metadata"),
            language,
        )
        msg = agent.act(ledger, msgs, 1, names)
        debate.model_calls += agent.calls
        debate.dropped += agent.dropped
        if msg is not None:
            msgs.append(msg)

    debate.messages = msgs
    debate.card = decide(plan, rec, msgs, lambda p: recommend(p, df, prof), language)
    debate.card["change_set"] = (
        _apply_change(session, debate.card["method"]) if debate.card["method"] else None
    )
    debate.seconds = time.perf_counter() - started
    return debate
