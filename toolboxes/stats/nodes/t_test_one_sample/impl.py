"""stats.t_test_one_sample — one-sample t-test with Cohen's d."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats import assumptions
from statflow_core.stats.apa import significant
from statflow_core.stats.columns import numeric, require
from statflow_core.stats.effects import d_magnitude
from statflow_core.stats.report import Table


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    col = require(df, params["column"], "variable")
    x = numeric(df, col).dropna().to_numpy(float)
    if len(x) < 2:
        raise NodeError(
            "Fewer than 2 values.",
            why="The test needs at least two values.",
            fix="Check the variable and missing values.",
            code="too_few_values",
        )
    mu = params["mu"]
    res = stats.ttest_1samp(x, mu, alternative=params["alternative"])
    ci = res.confidence_interval(params["confidence"])
    sd = float(np.std(x, ddof=1))
    d = (float(np.mean(x)) - mu) / sd if sd > 0 else float("nan")
    values = {
        "statistic": float(res.statistic),
        "df": float(res.df),
        "p": float(res.pvalue),
        "n": len(x),
        "mean": float(np.mean(x)),
        "sd": sd,
        "mu": mu,
        "ci_low": float(ci.low),
        "ci_high": float(ci.high),
        "cohen_d": d,
    }
    checks = [
        assumptions.normality({col: x}, "the Wilcoxon signed-rank test"),
        assumptions.extreme_values({col: x}),
    ]
    report = ctx.report(
        title=f"{col} compared with {mu:g}",
        method="One-sample t-test",
        values=values,
        template_values={
            "column": col,
            "confidence": params["confidence"],
            "significant": significant(values["p"]),
            "magnitude": d_magnitude(d),
        },
        tables=[
            Table(
                "One-sample t-test",
                [
                    ("n", "n", "int"),
                    ("mean", "M", "num2"),
                    ("sd", "SD", "num2"),
                    ("statistic", "t", "num2"),
                    ("df", "df", "int"),
                    ("p", "p", "p"),
                    ("ci_low", "CI low", "num2"),
                    ("ci_high", "CI high", "num2"),
                    ("cohen_d", "d", "num2"),
                ],
                [values],
            )
        ],
        checks=checks,
    )
    return {"report": report}
