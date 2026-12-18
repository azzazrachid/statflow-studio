"""Pitfall guardian: warnings about the workflow as a whole (knowledge/pitfalls.yaml, ADR 0014).

Looks at the executed results — never at raw data it has not been given — and returns warnings with an
explanation and, where one exists, a fix the UI can add as a visible node.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from statflow_core.advisor import knowledge
from statflow_core.advisor.plan import Plan, plan_from_question
from statflow_core.stats.report import Report

ADJUST = "stats.adjust_p"


@dataclass
class Pitfall:
    id: str
    label: str
    severity: str  # amber | red
    explain: str
    nodes: list[str] = field(default_factory=list)
    fix: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _fmt(template: str, **kw: Any) -> str:
    return " ".join(template.format(**kw).split())


def _tests(nodes: list[dict[str, Any]], results: dict[str, Any]) -> list[tuple[str, Report]]:
    """(node id, report) of executed nodes whose report has a p-value."""
    out = []
    for n in nodes:
        res = results.get(n["id"])
        if res is None or getattr(res, "status", "") not in ("done", "cached"):
            continue
        for value in (res.outputs or {}).values():
            if isinstance(value, Report) and value.values.get("p") is not None and n["type"] != ADJUST:
                out.append((n["id"], value))
                break
    return out


def check_workflow(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    results: dict[str, Any],
    question: str = "",
    plan: Plan | None = None,
) -> list[Pitfall]:
    info = knowledge.pitfalls()
    found: list[Pitfall] = []
    tests = _tests(nodes, results)

    # 1. many tests without correction
    corrected = {e["source"] for e in edges for n in nodes if n["id"] == e["target"] and n["type"] == ADJUST}
    uncorrected = [(nid, rep) for nid, rep in tests if nid not in corrected]
    rule = info["multiple_testing"]
    if len(uncorrected) >= rule["threshold"]:
        k = len(uncorrected)
        risk = round(100 * (1 - 0.95**k))
        found.append(
            Pitfall(
                "multiple_testing",
                rule["label"],
                "amber",
                _fmt(rule["explain"], n_tests=k, risk_pct=risk),
                [nid for nid, _ in uncorrected],
                {
                    "node": ADJUST,
                    "label": rule["fix"]["label"],
                    "params": {"method": "holm"},
                    "connect": [
                        {"source": nid, "source_port": "report", "target_port": f"test_{i}"}
                        for i, (nid, _) in enumerate(uncorrected[:8], 1)
                    ],
                },
            )
        )

    # 2. very small samples
    rule = info["small_sample"]
    for nid, rep in tests:
        v = rep.values
        n = v.get("n")
        if n is None and v.get("n_a") is not None:
            n = (v.get("n_a") or 0) + (v.get("n_b") or 0)
        if n is not None and n < rule["threshold"]:
            found.append(
                Pitfall(
                    "small_sample",
                    rule["label"],
                    "amber",
                    _fmt(rule["explain"], node=rep.title, n=int(n)),
                    [nid],
                )
            )

    # 3. overlapping predictors in regressions
    rule = info["multicollinearity"]
    for nid, rep in tests:
        for key, value in rep.values.items():
            if (
                key.startswith("coef.")
                and key.endswith(".vif")
                and value is not None
                and value >= rule["threshold"]
            ):
                term = key[len("coef.") : -len(".vif")]
                found.append(
                    Pitfall(
                        "multicollinearity",
                        rule["label"],
                        "red" if value >= 10 else "amber",
                        _fmt(rule["explain"], node=rep.title, predictor=term, vif=f"{value:.1f}"),
                        [nid],
                    )
                )

    # 4. causal wording on observational data
    if question or plan is not None:
        words = plan.causal_words if plan is not None else []
        observational = plan.observational if plan is not None else True
        if question and plan is None:
            from statflow_core.advisor.profile import DataProfile

            p = plan_from_question(question, DataProfile(0, []))
            words, observational = p.causal_words, p.observational
        if words and observational:
            rule = info["causal_language"]
            found.append(
                Pitfall("causal_language", rule["label"], "amber", _fmt(rule["explain"], word=words[0]))
            )
    return found
