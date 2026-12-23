"""Evidence ledger (ADR 0028): every fact StatFlow computed for this question, under a stable reference.

Agents cite references such as ``profile:final_grade:missing`` or ``check:t_test_welch:normality``; the
numbers they may write are the numbers in these facts (plus the question). Nothing here comes from a model.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

import pandas as pd

from statflow_core.advisor.engine import Recommendation
from statflow_core.advisor.plan import Plan
from statflow_core.advisor.profile import DataProfile
from statflow_core.guide.grounding import allowed_numbers

ID_WORDS = re.compile(
    r"(^|_)(id|subject|participant|person|patient|student|respondent|household|firm|country)s?($|_)", re.I
)
TIME_WORDS = re.compile(r"(^|_)(date|time|year|month|week|day|period|wave|quarter|t)($|_)", re.I)


@dataclass
class Fact:
    ref: str
    label: str
    value: Any
    source: str  # profile | plan | advisor | check | rule | design | node

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Ledger:
    facts: dict[str, Fact] = field(default_factory=dict)
    question: str = ""

    def add(self, ref: str, label: str, value: Any, source: str) -> str:
        self.facts[ref] = Fact(ref, label, value, source)
        return ref

    def refs(self) -> set[str]:
        return set(self.facts)

    def get(self, ref: str) -> Fact | None:
        return self.facts.get(ref)

    def numbers(self) -> set[float]:
        return allowed_numbers([f.value for f in self.facts.values()], self.question)

    def by_source(self, source: str) -> list[Fact]:
        return [f for f in self.facts.values() if f.source == source]

    def for_model(self, limit: int = 160) -> list[dict[str, Any]]:
        """Facts as the model sees them (metadata and computed values only; never rows)."""
        order = {"plan": 0, "advisor": 1, "check": 2, "rule": 3, "design": 4, "profile": 5, "node": 6}
        facts = sorted(self.facts.values(), key=lambda f: order.get(f.source, 9))
        return [{"ref": f.ref, "fact": f.label, "value": f.value} for f in facts[:limit]]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40] or "x"


def design_flags(df: pd.DataFrame, prof: DataProfile, plan: Plan) -> dict[str, Any]:
    """Signs that the design needs more than an independent-samples analysis (computed, not guessed)."""
    flags: dict[str, Any] = {}
    n = len(df)
    for c in prof.columns:
        if ID_WORDS.search(c.name) and 0 < c.unique < c.n and c.n == n - c.missing:
            flags.setdefault("repeated_ids", []).append({"column": c.name, "unique": c.unique, "rows": c.n})
        is_time = c.kind == "datetime" or (bool(TIME_WORDS.search(c.name)) and c.kind == "numeric")
        if is_time and c.unique > 1:
            flags.setdefault("time", []).append({"column": c.name, "unique": c.unique})
    if flags.get("repeated_ids") and flags.get("time"):
        flags["panel"] = True
    if plan.causal_words and plan.observational:
        flags["causal"] = list(plan.causal_words)
    if plan.design == "paired":
        flags["paired"] = True
    return flags


def build_ledger(
    df: pd.DataFrame,
    prof: DataProfile,
    plan: Plan,
    rec: Recommendation,
    *,
    question: str = "",
    rules: list[dict[str, Any]] | None = None,
    node_reports: dict[str, Any] | None = None,
) -> Ledger:
    led = Ledger(question=question)
    led.add("profile:n_rows", "rows in the data", prof.n_rows, "profile")
    focus = {
        plan.outcome,
        plan.group,
        plan.first,
        plan.second,
        plan.time,
        plan.event,
        *plan.predictors,
        *plan.variables,
    } - {""}
    for c in prof.columns:
        if focus and c.name not in focus:
            continue
        base = f"profile:{c.name}"
        led.add(f"{base}:measure", f"{c.name}: level of measurement", c.measure, "profile")
        led.add(f"{base}:missing", f"{c.name}: missing values", c.missing, "profile")
        led.add(f"{base}:unique", f"{c.name}: distinct values", c.unique, "profile")
        if c.levels:
            led.add(f"{base}:levels", f"{c.name}: levels", c.levels[:12], "profile")
            if c.kind == "categorical" and c.name in df:
                counts = df[c.name].astype("string").value_counts()
                led.add(
                    f"{base}:smallest_level",
                    f"{c.name}: rows in the smallest level",
                    int(counts.min()),
                    "profile",
                )
        if c.mean is not None:
            led.add(f"{base}:mean", f"{c.name}: mean", round(float(c.mean), 4), "profile")
        if c.sd is not None:
            led.add(f"{base}:sd", f"{c.name}: standard deviation", round(float(c.sd), 4), "profile")
    for k in ("goal", "design", "outcome", "group", "first", "second", "time", "event"):
        if getattr(plan, k):
            led.add(f"plan:{k}", f"plan {k}", getattr(plan, k), "plan")
    if plan.predictors:
        led.add("plan:predictors", "plan predictors", list(plan.predictors), "plan")
    led.add("plan:observational", "the data are observational", plan.observational, "plan")
    add_options(led, rec)
    for p in rec.problems:
        led.add(f"advisor:problem:{_slug(p)}", "advisor problem", p, "advisor")
    for r in rules or []:
        led.add(f"rule:{r['id']}", r.get("label", r["id"]), r.get("value", r.get("explain", "")), "rule")
    for key, value in design_flags(df, prof, plan).items():
        led.add(f"design:{key}", f"design sign: {key}", value, "design")
    for nid, rep in (node_reports or {}).items():
        values = {k: v for k, v in rep.values.items() if isinstance(v, int | float | str)}
        led.add(f"node:{nid}", f"result of {nid}: {rep.method}", {"answer": rep.answer, **values}, "node")
    return led


def add_options(led: Ledger, rec: Any, prefix: str = "") -> None:
    """The Advisor's options and their checks; ``prefix`` marks a plan variant (``variant:<key>:``)."""
    for o in rec.options:
        led.add(
            f"{prefix}kb:{o.id}",
            f"knowledge base method {o.name}",
            {"node": o.node, "status": o.status, "recommended": o.recommended, "reason": o.reason},
            "advisor",
        )
        for chk in o.checks:
            cid = chk.get("id") or _slug(chk.get("label", ""))
            led.add(
                f"{prefix}check:{o.id}:{cid}",
                f"{o.name}: {chk.get('label', cid)}",
                {"status": chk.get("status"), "detail": chk.get("detail", "")},
                "check",
            )
