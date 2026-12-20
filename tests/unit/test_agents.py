"""Multi-agent Method Advisor, Stage 1 (ADR 0028): schema, ledger, roles, Moderator, model agents, API."""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from statflow_core.advisor.engine import recommend
from statflow_core.advisor.plan import Plan
from statflow_core.advisor.profile import profile
from statflow_core.api.app import create_app
from statflow_core.graph import Workflow
from statflow_core.guide import GuideSession
from statflow_core.guide.agents import run_debate
from statflow_core.guide.agents.ledger import build_ledger, design_flags
from statflow_core.guide.agents.moderator import decide
from statflow_core.guide.agents.roles import active_roles
from statflow_core.guide.agents.schema import AgentMessage, Objection, PlanChange, check_message, parse_json
from statflow_core.guide.providers import ProviderError, Reply
from statflow_core.nodes.registry import get_registry
from tests.ai_actions.harness import new_executor

WF = {
    "nodes": [{"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}],
    "edges": [],
}
MODEL_ROLES = ("data_analyst", "methodologist", "econometrician", "critical_reviewer")


@pytest.fixture(scope="module")
def executor():
    return new_executor(get_registry())


def session(executor, wf=WF) -> GuideSession:
    return GuideSession(executor.registry, executor, wf)


class Script:
    name, model, leaves_machine = "script", "test", False

    def __init__(self, replies: list[Any]) -> None:
        self.replies = list(replies)
        self.sent: list[str] = []

    def chat(self, system, messages, tools, **_kw):
        self.sent.append(system + json.dumps(messages, default=str))
        if not self.replies:
            raise ProviderError("out of script")
        r = self.replies.pop(0)
        return Reply(r if isinstance(r, str) else json.dumps(r))


# ---------------------------------------------------------------- schema
def test_messages_are_parsed_validated_and_grounded():
    assert parse_json('Sure:\n```json\n{"claim": "x", "n": {"a": 1}}\n```') == {"claim": "x", "n": {"a": 1}}
    assert parse_json("no json here") is None
    refs, allowed = {"profile:n_rows", "kb:welch_t"}, {300.0}
    ok, errors = check_message(
        {
            "stance": "support",
            "claim": "300 rows is enough.",
            "method": "welch_t",
            "evidence": ["profile:n_rows"],
            "confidence": 85,
        },
        role="data_analyst",
        round_=1,
        source="model",
        refs=refs,
        allowed=allowed,
    )
    assert errors == [] and ok is not None and ok.confidence == 0.85 and ok.role == "data_analyst"
    _, errors = check_message(
        {
            "stance": "inform",
            "claim": "The effect is 0.73 and n = 412.",
            "evidence": ["kb:nope"],
            "confidence": 0.5,
        },
        role="methodologist",
        round_=1,
        source="model",
        refs=refs,
        allowed=allowed,
    )
    assert any("Unknown evidence" in e for e in errors) and any("0.73" in e and "412" in e for e in errors)
    _, errors = check_message(
        {"claim": "x", "confidence": 3000, "stance": "inform"},
        role="data_analyst",
        round_=1,
        source="model",
        refs=refs,
        allowed=allowed,
    )
    assert any("confidence" in e for e in errors)


def test_positions_without_a_method_are_kept_as_information_or_read_from_the_cited_method():
    refs, allowed = {"kb:welch_t", "kb:mann_whitney", "plan:goal"}, set()
    inferred, _ = check_message(
        {"stance": "propose", "claim": "Use it.", "evidence": ["kb:welch_t", "plan:goal"], "confidence": 0.7},
        role="methodologist",
        round_=1,
        source="model",
        refs=refs,
        allowed=allowed,
    )
    assert (
        inferred is not None
        and inferred.method == "welch_t"
        and inferred.stance == "propose"
        and inferred.adjusted
    )
    vague, _ = check_message(
        {
            "stance": "propose",
            "claim": "One of them.",
            "evidence": ["kb:welch_t", "kb:mann_whitney"],
            "confidence": 0.7,
        },
        role="methodologist",
        round_=1,
        source="model",
        refs=refs,
        allowed=allowed,
    )
    assert vague is not None and vague.stance == "inform" and "recorded as 'inform'" in vague.adjusted[0]


# ---------------------------------------------------------------- ledger and roles
def test_design_signs_are_computed_and_call_the_econometrician():
    rng = np.random.default_rng(3)
    df = pd.DataFrame(
        {
            "student_id": np.repeat(np.arange(40), 3),
            "wave": np.tile([1, 2, 3], 40),
            "score": rng.normal(size=120),
        }
    )
    prof = profile(df)
    flags = design_flags(df, prof, Plan(goal="describe", variables=["score"]))
    assert flags["repeated_ids"][0] == {"column": "student_id", "unique": 40, "rows": 120}
    assert flags["time"][0]["column"] == "wave" and flags["panel"] is True
    plan = Plan(goal="describe", variables=["score"])
    led = build_ledger(df, prof, plan, recommend(plan, df, prof))
    assert "econometrician" in active_roles(led) and "design:panel" in led.refs()
    flat = pd.DataFrame({"a": rng.normal(size=50), "b": rng.normal(size=50)})
    plan2 = Plan(goal="correlation", first="a", second="b")
    led2 = build_ledger(flat, profile(flat), plan2, recommend(plan2, flat, profile(flat)))
    assert "econometrician" not in active_roles(led2)
    assert led2.facts["profile:n_rows"].value == 50 and 50.0 in led2.numbers()


# ---------------------------------------------------------------- rules-only debates on real data
def test_rules_only_debate_reaches_the_advisors_method_with_evidence(executor):
    d = run_debate(session(executor), "Do students with tutoring get better final grades?")
    card = d.card
    assert card["method"]["id"] == "welch_t" and card["agreement"] == "consensus"
    assert set(card["method"]["supporters"]) >= {"methodologist", "assumption_checker"}
    assert all(m.evidence or m.stance == "inform" for m in d.messages)
    refs = d.ledger.refs()
    assert all(r in refs for m in d.messages for r in m.evidence)  # every citation resolves
    assert all(not m.objections or m.role != "methodologist" for m in d.messages)
    cs = card["change_set"]
    assert (
        cs["valid"]
        and cs["changes"][0]["op"] == "add_node"
        and cs["changes"][0]["node"]["type"] == "stats.t_test_independent"
    )
    assert d.mode == "rules" and d.model_calls == 0 and d.dropped == []


def test_failed_checks_and_causal_wording_reach_the_card(executor):
    corr = run_debate(session(executor), "Is final grade related to study hours?")
    assert corr.card["method"]["id"] == "spearman"
    pearson = next(a for a in corr.card["alternatives"] if a["id"] == "pearson")
    assert pearson["status"] == "red" and pearson["verified"]
    causal = run_debate(session(executor), "Does tutoring cause better final grades?")
    assert "econometrician" in causal.roles
    assert {w["code"] for w in causal.card["warnings"]} >= {"causal_language", "causal_design"}
    fr = run_debate(session(executor), "La note finale est-elle liée aux heures d'étude ?", language="fr")
    assert (
        fr.card["summary"].startswith("Recommandation")
        and fr.to_dict("fr")["roles"][0]["name"] == "Analyste des données"
    )


# ---------------------------------------------------------------- the Moderator
def _setup(executor, question: str):
    s = session(executor)
    d = run_debate(s, question)
    plan = Plan.from_dict(d.plan)
    df, prof = s.table(), s.data_profile()
    return d, plan, recommend(plan, df, prof), (lambda p: recommend(p, df, prof))


def test_a_majority_cannot_override_the_advisor_or_a_red_check(executor):
    d, plan, rec, evaluate = _setup(executor, "Is final grade related to study hours?")
    crowd = [
        AgentMessage(
            role=r,
            source="model",
            stance="propose",
            claim="Pearson is standard.",
            method="pearson",
            evidence=["kb:pearson"],
            confidence=1.0,
        )  # type: ignore[arg-type]
        for r in MODEL_ROLES
    ]
    card = decide(plan, rec, d.messages + crowd, evaluate)
    assert card["method"]["id"] == "spearman"  # Pearson has a red check: never accepted
    assert card["agreement"] == "disputed"  # and the disagreement is shown, not hidden
    unknown = AgentMessage(
        role="econometrician",
        source="model",
        stance="propose",
        claim="Use a mixed model.",
        method="mixed_model",
        evidence=["plan:goal"],
        confidence=0.9,
    )  # type: ignore[arg-type]
    card2 = decide(plan, rec, [*d.messages, unknown], evaluate)
    alt = next(a for a in card2["alternatives"] if a["name"] == "mixed_model")
    assert alt["verified"] is False and card2["method"]["id"] == "spearman"


def test_blockers_stay_unresolved_and_plan_changes_need_evidence(executor):
    d, plan, rec, evaluate = _setup(executor, "Do students with tutoring get better final grades?")
    block = AgentMessage(
        role="critical_reviewer",
        source="model",
        stance="inform",
        claim="The groups were self-selected.",
        objections=[Objection(text="Self-selection into tutoring.", severity="blocker", code="selection")],
        confidence=0.8,
    )  # type: ignore[arg-type]
    card = decide(plan, rec, [*d.messages, block], evaluate)
    assert card["agreement"] == "disputed" and card["unresolved"][0]["code"] == "selection"
    no_ev = AgentMessage(
        role="data_analyst",
        source="model",
        stance="propose",
        claim="Compare by gender.",
        plan_changes=[PlanChange(field="group", value="gender")],
        confidence=0.6,
    )  # type: ignore[arg-type]
    assert all(a["plan"] == "base" for a in decide(plan, rec, [*d.messages, no_ev], evaluate)["alternatives"])
    with_ev = no_ev.model_copy(update={"evidence": ["profile:n_rows"]})
    alts = decide(plan, rec, [*d.messages, with_ev], evaluate)["alternatives"]
    assert any(a["plan"] == "group=gender" and a["verified"] for a in alts)


# ---------------------------------------------------------------- model agents
def test_model_messages_are_retried_once_then_dropped_and_see_no_rows(executor):
    good = {
        "stance": "support",
        "claim": "Welch's t-test fits: the outcome is a scale.",
        "method": "welch_t",
        "evidence": ["kb:welch_t"],
        "confidence": 0.8,
    }
    provider = Script(
        [
            {
                "stance": "inform",
                "claim": "The mean difference is 7.77.",
                "evidence": [],
                "confidence": 0.5,
            },  # ungrounded
            good,  # the retry is accepted
            "not json",
            "still not json",  # methodologist: dropped
            good,
            good,  # econometrician (causal question) and critical reviewer
        ]
    )
    d = run_debate(
        session(executor), "Does tutoring cause better final grades?", {r: provider for r in MODEL_ROLES}
    )
    model_msgs = [m for m in d.messages if m.source == "model"]
    assert [m.role for m in model_msgs] == ["data_analyst", "econometrician", "critical_reviewer"]
    assert [x.role for x in d.dropped] == ["methodologist"] and "not a JSON object" in d.dropped[0].errors[0]
    assert d.model_calls == 6 and "7.77" in provider.sent[1] and "not in the facts" in provider.sent[1]
    sent = "\n".join(provider.sent)
    assert "<data" in sent and "S001" not in sent and "Engineering" not in sent  # facts only, never rows
    assert d.card["method"]["id"] == "welch_t"


# ---------------------------------------------------------------- API
def test_api_runs_rules_only_and_refuses_without_data(executor):
    c = TestClient(create_app(token=""))
    body = c.post(
        "/api/agents/recommend",
        json={
            "workflow": WF,
            "question": "Do students with tutoring get better final grades?",
            "provider": "off",
        },
    ).json()
    assert body["mode"] == "rules" and body["card"]["method"]["id"] == "welch_t"
    assert body["messages"][0]["name"] == "Data Analyst" and body["evidence"]
    empty = c.post(
        "/api/agents/recommend",
        json={"workflow": {"nodes": [], "edges": []}, "question": "x", "provider": "off"},
    )
    assert empty.status_code == 422
    assert (
        c.post("/api/agents/recommend", json={"workflow": WF, "question": "x", "sharing": "all"}).status_code
        == 422
    )
    assert {r["id"] for r in c.get("/api/agents/roles").json()["roles"]} >= {"moderator", "econometrician"}


# ---------------------------------------------------------------- Stage 2: rounds
class ByRole:
    """Scripted provider answering per role (read from the system prompt); records what each role saw."""

    name, model, leaves_machine = "script", "test", False

    def __init__(self, script: dict[str, list[Any]]) -> None:
        self.script = {k: list(v) for k, v in script.items()}
        self.seen: list[tuple[str, str]] = []

    def chat(self, system, messages, tools, **_kw):
        role = next(r for r in self.script if f"You are the {r}" in system)
        self.seen.append((role, json.dumps(messages, default=str)))
        queue = self.script[role]
        return Reply(json.dumps(queue.pop(0) if len(queue) > 1 else queue[0]))


SUPPORT = {
    "stance": "support",
    "claim": "Welch's t-test fits.",
    "method": "welch_t",
    "evidence": ["kb:welch_t"],
    "confidence": 0.8,
}
BLOCK = {
    "stance": "oppose",
    "claim": "Self-selection into tutoring biases the comparison.",
    "method": "welch_t",
    "evidence": ["plan:observational"],
    "confidence": 0.7,
    "objections": [
        {
            "text": "Self-selection into tutoring.",
            "severity": "blocker",
            "code": "selection",
            "target": "welch_t",
        }
    ],
}
Q = "Do students with tutoring get better final grades?"


def _roles(p):
    return {"data_analyst": p, "methodologist": p, "critical_reviewer": p}


def test_a_withdrawn_objection_ends_the_debate_in_round_two(executor):
    p = ByRole({"Data Analyst": [SUPPORT], "Methodologist": [SUPPORT], "Critical Reviewer": [BLOCK, SUPPORT]})
    d = run_debate(session(executor), Q, _roles(p))
    assert [r["agreement"] for r in d.rounds_log] == ["disputed", "consensus"]
    assert d.rounds == 2 and d.stop_reason == "consensus" and d.card["agreement"] == "consensus"
    assert d.card["unresolved"] == []  # the latest message of each role counts
    round2 = [seen for role, seen in p.seen if role == "Critical Reviewer"][1]
    assert "moderator_position" in round2 and "Self-selection" in round2
    assert {m.round for m in d.messages} == {1, 2}


def test_a_round_that_changes_nothing_stops_the_debate(executor):
    p = ByRole({"Data Analyst": [SUPPORT], "Methodologist": [SUPPORT], "Critical Reviewer": [BLOCK]})
    d = run_debate(session(executor), Q, _roles(p))
    assert d.rounds == 2 and d.stop_reason == "no_change"
    assert d.card["agreement"] == "disputed" and d.card["unresolved"][0]["code"] == "selection"
    assert d.card["method"]["id"] == "welch_t"  # the method is still the Advisor's; the blocker stays visible


def test_debates_never_exceed_three_rounds(executor):
    flip = [BLOCK, SUPPORT | {"stance": "propose", "method": "mann_whitney", "evidence": ["kb:mann_whitney"]}]
    p = ByRole(
        {"Data Analyst": [SUPPORT], "Methodologist": [SUPPORT], "Critical Reviewer": [*flip, BLOCK, *flip]}
    )
    d = run_debate(session(executor), Q, _roles(p))
    assert d.rounds == 3 and d.stop_reason == "max_rounds" and len(d.rounds_log) == 3
    one = run_debate(
        session(executor),
        Q,
        _roles(ByRole({"Data Analyst": [SUPPORT], "Methodologist": [SUPPORT], "Critical Reviewer": [BLOCK]})),
        max_rounds=1,
    )
    assert one.rounds == 1 and one.stop_reason == "max_rounds"


def test_plan_variants_are_checked_by_the_advisor_in_the_next_round(executor):
    variant = {
        "stance": "propose",
        "claim": "Compare by gender instead.",
        "plan_changes": [{"field": "group", "value": "gender"}],
        "evidence": ["profile:n_rows"],
        "confidence": 0.6,
    }
    p = ByRole({"Data Analyst": [variant], "Methodologist": [SUPPORT], "Critical Reviewer": [SUPPORT]})
    d = run_debate(session(executor), Q, _roles(p))
    checks = [m for m in d.messages if m.role == "assumption_checker" and m.round == 2]
    assert checks and all(c.plan_changes[0].value == "gender" for c in checks)
    assert all(
        r.startswith("variant:group=gender:") and r in d.ledger.refs() for c in checks for r in c.evidence
    )
    alt = [a for a in d.card["alternatives"] if a["plan"] == "group=gender"]
    assert alt and "assumption_checker" in alt[0]["supporters"] + d.card["method"]["supporters"]
    assert d.card["method"]["plan"] == "base"  # more support for the original question keeps it


def test_rules_only_debates_stop_after_one_round(executor):
    d = run_debate(session(executor), Q)
    assert d.rounds == 1 and d.stop_reason == "consensus"
    dd = d.to_dict()
    assert dd["rounds_log"][0]["round"] == 1 and dd["max_rounds"] == 3


def test_streamed_debate_sends_messages_rounds_then_the_card(executor):
    c = TestClient(create_app(token=""))
    body = {"workflow": WF, "question": Q, "provider": "off", "turn_id": "t1"}
    with c.stream("POST", "/api/agents/recommend/stream", json=body) as r:
        events = [json.loads(line[6:]) for line in r.iter_lines() if line.startswith("data: ")]
    kinds = [e["type"] for e in events]
    assert kinds[0] == "start" and kinds[-1] == "done" and "round" in kinds
    assert kinds.count("message") == len(events[-1]["result"]["messages"])
    assert events[-1]["result"]["stop_reason"] == "consensus"


def test_a_cancelled_debate_stops_between_turns_and_says_so(executor):
    import threading

    stop = threading.Event()
    stop.set()
    p = ByRole({"Data Analyst": [SUPPORT], "Methodologist": [SUPPORT], "Critical Reviewer": [BLOCK]})
    d = run_debate(session(executor), Q, _roles(p), cancel=stop)
    assert d.stop_reason == "cancelled" and d.model_calls == 0 and d.card["method"]["id"] == "welch_t"


def test_kept_debates_are_reproduced_in_the_report_appendix_with_ai_marked(executor):
    from statflow_core.reports.document import build_document
    from statflow_core.reports.render import render

    p = ByRole({"Data Analyst": [SUPPORT], "Methodologist": [SUPPORT], "Critical Reviewer": [BLOCK, SUPPORT]})
    d = run_debate(session(executor), Q, _roles(p)).to_dict() | {"model": "test"}
    node = d["card"]["change_set"]["changes"][0]["node"]
    target = node["inputs"][0]["target_port"]
    wf = {
        "nodes": [*WF["nodes"], {"id": "tt", "type": node["type"], "params": node["params"]}],
        "edges": [{"source": "read", "source_port": "table", "target": "tt", "target_port": target}],
    }
    results = executor.run(Workflow.model_validate(wf))
    doc = build_document(wf, results, debates=[d], diagram=False)
    texts = [b.text for b in doc.blocks] + [i for b in doc.blocks for i in b.items]
    assert "Method decisions (multi-agent debate)" in texts and f"Question: {Q}" in texts
    assert any(x.startswith("Round 2 · Critical Reviewer (AI, support welch_t)") for x in texts)
    assert any("[evidence: kb:welch_t]" in x for x in texts)
    ai = next(
        b for b in doc.blocks if b.kind == "paragraph" and "Method decisions" in b.text and b.style != "muted"
    )
    assert ai is not None  # the "Use of AI assistance" statement names the debate
    fr = build_document(wf, results, debates=[d], diagram=False, language="fr")
    assert any(b.text == "Choix de la méthode (débat multi-agents)" for b in fr.blocks)
    assert render(doc, "docx", "apa")[:2] == b"PK"
    rules_only = run_debate(session(executor), Q).to_dict()
    plain = build_document(wf, results, debates=[rules_only], diagram=False)
    assert not any("Method decisions" in b.text and b.kind == "paragraph" for b in plain.blocks)


def test_a_message_cannot_veto_the_method_it_proposes_and_fact_refs_are_read_as_codes():
    # seen with qwen2.5:3b: "propose welch_t" with an untargeted blocker repeating a computed warning
    refs, allowed = {"kb:welch_t", "rule:causal_language"}, set()
    msg, errors = check_message(
        {
            "stance": "propose",
            "claim": "Welch's t-test fits, but the data are observational.",
            "evidence": ["kb:welch_t", "rule:causal_language"],
            "confidence": 0.8,
            "objections": [
                {"text": "No causal claim.", "severity": "blocker"},
                {
                    "text": "Causal wording.",
                    "severity": "blocker",
                    "code": "rule:causal_language",
                    "target": "mann_whitney",
                },
            ],
        },
        role="methodologist",
        round_=1,
        source="model",
        refs=refs,
        allowed=allowed,
    )
    assert errors == [] and msg is not None and msg.method == "welch_t"
    assert [o.severity for o in msg.objections] == ["warning", "blocker"]  # a blocker on another method stays
    assert msg.objections[1].code == "causal_language"
    assert any("recorded as a warning" in a for a in msg.adjusted)
