"""Method Advisor: plan + data → recommended method, alternatives and traffic-light checks (ADR 0014).

The rules engine is deterministic and has the final word: a method that is not in methods.yaml, or whose
requirements the data do not meet, is returned as "unverified" — whoever proposed it (the user or the AI).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import Any

import pandas as pd

from statflow_core.advisor import knowledge
from statflow_core.advisor.checks import CHECKS
from statflow_core.advisor.plan import Plan
from statflow_core.advisor.profile import DataProfile, profile
from statflow_core.stats.report import Check

ORDER = {"grey": 0, "green": 1, "amber": 2, "red": 3}


def overall_status(checks: list[Check]) -> str:
    return max((c.status for c in checks), key=lambda s: ORDER[s], default="grey")


@dataclass
class MethodOption:
    id: str
    node: str
    name: str
    params: dict[str, Any]
    status: str
    checks: list[dict[str, Any]]
    pros: list[str]
    cons: list[str]
    recommended: bool = False
    reason: str = ""
    chart: dict[str, Any] | None = None
    verified: bool = True


@dataclass
class Recommendation:
    goal: str
    options: list[MethodOption] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    @property
    def recommended(self) -> MethodOption | None:
        return next((o for o in self.options if o.recommended), None)

    def to_dict(self) -> dict[str, Any]:
        return {"goal": self.goal, "options": [asdict(o) for o in self.options], "problems": self.problems}


# ----------------------------------------------------------------------------- parameter templates
def resolve(value: Any, plan: Plan) -> Any:
    """Replace "$field" placeholders by plan values (recursively)."""
    if isinstance(value, dict):
        return {k: resolve(v, plan) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, plan) for v in value]
    if not isinstance(value, str) or not value.startswith("$"):
        return value
    key = value[1:]
    special = {
        "outcome_list": plan.variables or ([plan.outcome] if plan.outcome else []),
        "outcome_and_predictors": [plan.outcome, *plan.predictors] if plan.outcome else list(plan.predictors),
        "predictor": plan.predictors[0] if plan.predictors else "",
    }
    if key in special:
        return special[key]
    return getattr(plan, key)


# ----------------------------------------------------------------------------- applicability
def _measure(prof: DataProfile, col: str) -> str:
    c = prof.column(col)
    return c.measure if c else ""


def _unmet(method: dict[str, Any], plan: Plan, prof: DataProfile) -> list[str]:
    """Why the method does not apply to this plan and data (empty list = it applies)."""
    why: list[str] = []
    req = method.get("applies") or {}
    role_labels = {
        "outcome": "an outcome",
        "first": "the first measurement",
        "second": "the second measurement",
        "time": "a time variable",
    }
    for role, label in role_labels.items():
        if role in req:
            col = getattr(plan, role)
            if not col:
                why.append(f"needs {label}")
            elif prof.column(col) is None:
                why.append(f"'{col}' is not a column of the data")
            elif _measure(prof, col) not in req[role]:
                why.append(
                    f"'{col}' is {_measure(prof, col)}, but this method needs {' or '.join(req[role])}"
                )
    if req.get("event") and not plan.event:
        why.append("needs an event indicator")
    if "variables" in req:
        for v in plan.variables:
            if prof.column(v) is None:
                why.append(f"'{v}' is not a column of the data")
            elif _measure(prof, v) not in req["variables"]:
                wanted = " or ".join(req["variables"])
                why.append(f"'{v}' is {_measure(prof, v)}, but this method needs {wanted}")
    if len(plan.variables) < req.get("variables_min", 0):
        why.append(f"needs at least {req['variables_min']} variables")
    if "group" in req:
        if not plan.group:
            why.append("needs a grouping variable")
        elif _measure(prof, plan.group) not in req["group"]:
            why.append(f"'{plan.group}' is {_measure(prof, plan.group)}, but categories are needed")
    if "groups" in req:
        lo, hi = req["groups"]
        col = prof.column(plan.group) if plan.group else None
        if col is None:
            why.append("needs a grouping variable")
        elif not lo <= col.unique <= hi:
            why.append(f"'{plan.group}' has {col.unique} groups (this method needs {lo}–{hi})")
    if "design" in req and plan.design != req["design"]:
        why.append(f"is for a {req['design']} design")
    if "predictors" in req:
        if not plan.predictors:
            why.append("needs a second variable")
        for p in plan.predictors:
            if _measure(prof, p) not in req["predictors"]:
                why.append(
                    f"'{p}' is {_measure(prof, p)}, but this method needs {' or '.join(req['predictors'])}"
                )
    if len(plan.predictors) < req.get("predictors_min", 0):
        why.append("needs at least one predictor")
    if len(plan.items) < req.get("items_min", 0):
        why.append(f"needs at least {req['items_min']} items")
    if method["goal"] == "compare_to_value" and plan.mu is None:
        why.append("needs the value to compare with")
    return why


def _run_checks(method: dict[str, Any], plan: Plan, df: pd.DataFrame) -> list[Check]:
    info = knowledge.assumptions()
    out: list[Check] = []
    for aid in method.get("assumptions", []):
        fn = CHECKS.get(info[aid]["check"])
        if fn is None:
            continue
        try:
            c = fn(df, plan)
        except Exception as exc:  # a check must never break the advice
            c = Check(aid, info[aid]["label"], "grey", f"Could not be checked ({exc}).")
        c.id = aid
        out.append(c)
    return out


def _option(method: dict[str, Any], plan: Plan, df: pd.DataFrame) -> MethodOption:
    checks = _run_checks(method, plan, df)
    status = overall_status(checks) if checks else "green"
    if status == "grey":
        status = "green"
    chart = method.get("chart")
    return MethodOption(
        id=method["id"],
        node=method["node"],
        name=method["name"],
        params=resolve(method.get("params") or {}, plan),
        status=status,
        checks=[c.to_dict() for c in checks],
        pros=list(method.get("pros", [])),
        cons=list(method.get("cons", [])),
        chart=resolve(chart, plan) if chart else None,
    )


def reverse_worded(df: pd.DataFrame, items: list[str]) -> list[str]:
    """Items that correlate negatively with the sum of the other items of their scale (≥ 3 items).

    A negative corrected item–total correlation is the usual sign of an item worded the other way round.
    """
    cols = [c for c in items if c in df.columns]
    if len(cols) < 3:
        return []
    data = df[cols].apply(pd.to_numeric, errors="coerce").dropna()
    if len(data) < 10:
        return []
    out = []
    for c in cols:
        rest = data.drop(columns=c).sum(axis=1)
        r = data[c].corr(rest)
        if pd.notna(r) and r < 0:
            out.append(c)
    return out


def _questionnaire(plan: Plan, df: pd.DataFrame, prof: DataProfile) -> Recommendation:
    """A questionnaire is several analyses: reverse-worded items, reliability per scale, dimensions."""
    rec = Recommendation(goal="questionnaire")
    scales = {k: [i for i in v if prof.column(i) is not None] for k, v in plan.scales.items()}
    scales = {k: v for k, v in scales.items() if len(v) >= 2}
    if not scales:
        rec.problems.append(
            "No questionnaire scale was found: StatFlow looks for rating items with numbered names "
            "(sat1, sat2, …). Choose the items in the plan card."
        )
        return rec
    reverse = [i for items in scales.values() for i in reverse_worded(df, items)]
    if reverse:
        rec.options.append(
            MethodOption(
                id="reverse_items",
                node="survey.reverse_items",
                name="Reverse negatively worded items",
                params={"items": reverse, "mode": "replace"},
                status="amber",
                checks=[],
                pros=["Makes every item point the same way before reliability and scores."],
                cons=["Check the questionnaire wording: reverse only items that are worded negatively."],
                recommended=True,
                reason=", ".join(reverse) + " go against the other items of their scale; they look "
                "negatively worded and are reversed first.",
            )
        )
    for name, items in scales.items():
        sub = recommend(replace(plan, goal="reliability", items=items, scales={}), df, prof)
        for o in sub.options[:1]:
            o.name = f"{o.name} — {name}"
            rec.options.append(o)
    all_items = [i for v in scales.values() for i in v]
    if len(scales) >= 2 and len(all_items) >= 6:
        sub = recommend(replace(plan, goal="structure", items=all_items, scales={}), df, prof)
        rec.options += sub.options[:1]
    return rec


def recommend(plan: Plan, df: pd.DataFrame, prof: DataProfile | None = None) -> Recommendation:
    prof = prof or profile(df)
    rec = Recommendation(goal=plan.goal)
    if not plan.goal:
        rec.problems.append("Choose what you want to know first.")
        return rec
    if plan.goal == "questionnaire":
        return _questionnaire(plan, df, prof)
    candidates: list[tuple[dict[str, Any], list[str]]] = []
    rejected: list[tuple[dict[str, Any], list[str]]] = []
    for m in knowledge.methods():
        if m["goal"] != plan.goal:
            continue
        why = _unmet(m, plan, prof)
        (rejected if why else candidates).append((m, why))
    if not candidates:
        reasons = sorted({w for _, ws in rejected for w in ws})
        rec.problems.append(
            "No method in StatFlow's knowledge base fits this plan: " + "; ".join(reasons) + "."
            if reasons
            else "No method fits this plan."
        )
        return rec
    options = [_option(m, plan, df) for m, _ in candidates]
    by_id = {o.id: o for o in options}
    first = options[0]
    chosen = first
    method0 = candidates[0][0]
    if first.status == "red":
        alt_map = method0.get("alternative_if_violated") or {}
        red = [c["id"] for c in first.checks if c["status"] == "red"]
        alt_id = next((alt_map[r] for r in red if r in alt_map and alt_map[r] in by_id), None)
        if alt_id:
            chosen = by_id[alt_id]
            labels = ", ".join(c["label"].lower() for c in first.checks if c["status"] == "red")
            chosen.reason = f"Recommended instead of {first.name} because a check failed ({labels})."
        else:
            safe = next((o for o in options if o.status != "red"), None)
            if safe is not None:
                chosen = safe
                chosen.reason = f"{first.name} has a failed check; this method does not need it."
    if not chosen.reason:
        chosen.reason = (
            "Fits the plan and the data; all checks passed."
            if chosen.status == "green"
            else "Fits the plan and the data; look at the amber checks."
            if chosen.status == "amber"
            else "Fits the plan, but a check failed — read the details before relying on the result."
        )
    chosen.recommended = True
    rec.options = [chosen] + [o for o in options if o is not chosen]
    return rec


def verify(node_type: str, params: dict[str, Any], plan: Plan, df: pd.DataFrame) -> MethodOption:
    """Check a method proposed by someone else (e.g. the AI) against the knowledge base and the data."""
    rec = recommend(plan, df)
    for o in rec.options:
        if o.node == node_type and all(o.params.get(k) == v for k, v in params.items() if k in o.params):
            return o
    return MethodOption(
        id="unverified",
        node=node_type,
        name=node_type,
        params=params,
        status="amber",
        checks=[],
        pros=[],
        cons=[],
        reason="This method is not recommended by StatFlow's knowledge base for this plan; it is shown as "
        "unverified. " + ("; ".join(rec.problems) if rec.problems else ""),
        verified=False,
    )
