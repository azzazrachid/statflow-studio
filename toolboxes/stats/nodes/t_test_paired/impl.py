"""stats.t_test_paired — paired t-test on first − second, with Cohen's d_z."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats import assumptions
from statflow_core.stats.apa import significant
from statflow_core.stats.columns import paired_samples
from statflow_core.stats.effects import d_magnitude
from statflow_core.stats.report import Table


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    a, xa, b, xb = paired_samples(df, params, ctx)
    if len(xa) < 2:
        raise NodeError(
            "Fewer than 2 complete pairs.",
            why="A paired test needs at least two pairs.",
            fix="Check the variables and missing values.",
            code="too_few_values",
        )
    d = xa - xb
    res = stats.ttest_rel(xa, xb, alternative=params["alternative"])
    ci = res.confidence_interval(params["confidence"])
    sd = float(np.std(d, ddof=1))
    dz = float(np.mean(d)) / sd if sd > 0 else float("nan")
    values = {
        "statistic": float(res.statistic),
        "df": float(res.df),
        "p": float(res.pvalue),
        "n": len(d),
        "mean_diff": float(np.mean(d)),
        "sd_diff": sd,
        "ci_low": float(ci.low),
        "ci_high": float(ci.high),
        "cohen_dz": dz,
        "mean_a": float(np.mean(xa)),
        "mean_b": float(np.mean(xb)),
    }
    # two-column layout: the template words "the measurement" per language
    outcome = params.get("outcome") if params["layout"] == "long" else ""
    checks = [
        assumptions.normality({"differences": d}, "the Wilcoxon signed-rank test", "differences"),
        assumptions.extreme_values({"differences": d}),
    ]
    alternatives = []
    if checks[0].status == "red":
        keep = {
            k: params[k]
            for k in (
                "layout",
                "first",
                "second",
                "outcome",
                "group",
                "subject",
                "level_first",
                "level_second",
                "alternative",
            )
            if params.get(k)
        }
        alternatives.append(
            {
                "node": "stats.wilcoxon",
                "label": "Wilcoxon signed-rank test",
                "params": keep,
                "reason": checks[0].detail,
            }
        )
    report = ctx.report(
        title=f"{a} vs {b} (paired)",
        method="Paired t-test",
        values=values,
        template_values={
            "a": a,
            "b": b,
            "outcome": outcome,
            "confidence": params["confidence"],
            "significant": significant(values["p"]),
            "magnitude": d_magnitude(dz),
        },
        tables=[
            Table(
                "Measurements",
                [
                    ("m", "Measurement", "text"),
                    ("n", "n", "int"),
                    ("mean", "M", "num2"),
                    ("sd", "SD", "num2"),
                ],
                [
                    {"m": a, "n": len(xa), "mean": np.mean(xa), "sd": np.std(xa, ddof=1)},
                    {"m": b, "n": len(xb), "mean": np.mean(xb), "sd": np.std(xb, ddof=1)},
                    {"m": f"{a} − {b}", "n": len(d), "mean": np.mean(d), "sd": sd},
                ],
            ),
            Table(
                "Paired t-test",
                [
                    ("statistic", "t", "num2"),
                    ("df", "df", "int"),
                    ("p", "p", "p"),
                    ("mean_diff", "Mean difference", "num2"),
                    ("ci_low", "CI low", "num2"),
                    ("ci_high", "CI high", "num2"),
                    ("cohen_dz", "d_z", "num2"),
                ],
                [values],
            ),
        ],
        checks=checks,
        alternatives=alternatives,
    )
    return {"report": report}
