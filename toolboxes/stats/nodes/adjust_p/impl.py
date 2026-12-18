"""stats.adjust_p — Holm / Bonferroni / Benjamini–Hochberg adjustment of the p-values of several tests."""

from __future__ import annotations

from typing import Any

import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.posthoc import adjust_p
from statflow_core.stats.report import Check, Report, Table

NAMES = {"holm": "Holm", "bonferroni": "Bonferroni", "BH": "Benjamini–Hochberg"}


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    tests: list[tuple[str, float]] = []
    for i in range(1, 9):
        rep = inputs.get(f"test_{i}")
        if rep is None:
            continue
        if not isinstance(rep, Report) or "p" not in rep.values or rep.values["p"] is None:
            raise NodeError(
                f"Input 'Test {i}' has no p-value.",
                why="Only statistical tests (t-test, ANOVA, chi-square, correlation…) can be corrected.",
                fix="Connect the Result output of a test node.",
                code="no_p_value",
            )
        tests.append((f"{i}. {rep.title}", float(rep.values["p"])))
    if len(tests) < 2:
        raise NodeError(
            "Connect at least two tests.", why="A correction needs several p-values.", fix="", code="too_few"
        )
    method, alpha = params["method"], float(params["alpha"])
    adjusted = adjust_p([p for _, p in tests], method)
    rows = [
        {
            "test": name,
            "p": p,
            "p_adj": q,
            "significant": "yes" if q < alpha else "no",
            "was_significant": p < alpha,
        }
        for (name, p), q in zip(tests, adjusted, strict=True)
    ]
    n_sig = sum(r["p_adj"] < alpha for r in rows)
    n_lost = sum(r["was_significant"] and r["p_adj"] >= alpha for r in rows)
    values: dict[str, Any] = {"n": len(rows), "n_significant": n_sig, "n_lost": n_lost, "alpha": alpha}
    for i, r in enumerate(rows, 1):
        values[f"p_adj.{i}"] = r["p_adj"]
        values[f"p.{i}"] = r["p"]
    table = Table(
        f"{NAMES[method]}-adjusted p-values",
        [
            ("test", "Test", "text"),
            ("p", "p", "p"),
            ("p_adj", "Adjusted p", "p"),
            ("significant", "Significant", "text"),
        ],
        [{k: r[k] for k in ("test", "p", "p_adj", "significant")} for r in rows],
        note=f"Significance level α = {alpha}.",
    )
    check = Check(
        "family",
        "Tests answer related questions",
        "grey",
        "Correct together only tests that belong to the same question; "
        "unrelated analyses need no joint correction.",
    )
    report = ctx.report(
        title="Correct for multiple tests",
        method=f"{NAMES[method]} correction",
        values=values,
        template_values={
            "rows": rows,
            "n": len(rows),
            "n_sig": n_sig,
            "n_lost": n_lost,
            "method_name": NAMES[method],
            "alpha": alpha,
        },
        tables=[table],
        checks=[check],
    )
    return {
        "report": report,
        "table": pd.DataFrame([{k: r[k] for k in ("test", "p", "p_adj", "significant")} for r in rows]),
    }
