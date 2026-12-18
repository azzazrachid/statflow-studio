"""stats.t_test_independent — Welch (default) or Student two-sample t-test with Cohen's d and Hedges' g."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from statflow_core.nodes.types import NodeContext
from statflow_core.stats import assumptions
from statflow_core.stats.apa import significant
from statflow_core.stats.columns import require, two_groups
from statflow_core.stats.effects import d_magnitude
from statflow_core.stats.report import Table


def group_table(groups: dict[str, np.ndarray]) -> pd.DataFrame:
    rows = []
    for name, x in groups.items():
        sd = float(np.std(x, ddof=1)) if len(x) > 1 else float("nan")
        rows.append(
            {
                "group": name,
                "n": len(x),
                "mean": float(np.mean(x)),
                "sd": sd,
                "se": sd / math.sqrt(len(x)),
                "median": float(np.median(x)),
            }
        )
    return pd.DataFrame(rows)


GROUP_COLUMNS = [
    ("group", "Group", "text"),
    ("n", "n", "int"),
    ("mean", "M", "num2"),
    ("sd", "SD", "num2"),
    ("se", "SE", "num2"),
    ("median", "Mdn", "num2"),
]


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    outcome = require(df, params["outcome"], "outcome")
    group = require(df, params["group"], "grouping variable")
    a, xa, b, xb = two_groups(df, outcome, group, params["first"], params["second"], ctx)
    welch = params["variant"] == "welch"
    alt = params["alternative"]
    conf = params["confidence"]
    res = stats.ttest_ind(xa, xb, equal_var=not welch, alternative=alt)
    ci = res.confidence_interval(conf)
    na, nb = len(xa), len(xb)
    pooled = math.sqrt(((na - 1) * np.var(xa, ddof=1) + (nb - 1) * np.var(xb, ddof=1)) / (na + nb - 2))
    d = (np.mean(xa) - np.mean(xb)) / pooled if pooled > 0 else float("nan")
    values = {
        "statistic": float(res.statistic),
        "df": float(res.df),
        "p": float(res.pvalue),
        "mean_a": float(np.mean(xa)),
        "mean_b": float(np.mean(xb)),
        "n_a": na,
        "n_b": nb,
        "mean_diff": float(np.mean(xa) - np.mean(xb)),
        "ci_low": float(ci.low),
        "ci_high": float(ci.high),
        "cohen_d": float(d),
        "hedges_g": float(d * (1 - 3 / (4 * (na + nb) - 9))),
    }
    groups = {a: xa, b: xb}
    method = "Welch's t-test" if welch else "Student's t-test"
    checks = [
        assumptions.normality(groups, "the Mann–Whitney test"),
        assumptions.equal_variances(groups, required=not welch, alternative="Welch's t-test"),
        assumptions.extreme_values(groups),
    ]
    common = {"outcome": outcome, "group": group, "first": a, "second": b}
    alternatives = []
    if checks[0].status == "red":
        alternatives.append(
            {
                "node": "stats.mann_whitney",
                "label": "Mann–Whitney test",
                "params": {**common, "alternative": alt},
                "reason": checks[0].detail,
            }
        )
    if checks[1].status == "red":
        alternatives.append(
            {
                "node": "stats.t_test_independent",
                "label": "Welch's t-test",
                "params": {**common, "variant": "welch", "alternative": alt},
                "reason": checks[1].detail,
            }
        )
    gt = group_table(groups)
    report = ctx.report(
        title=f"{outcome} by {group}: {a} vs {b}",
        method=method,
        values=values,
        template_values={
            **common,
            "a": a,
            "b": b,
            "method": method,
            "confidence": conf,
            "significant": significant(values["p"]),
            "magnitude": d_magnitude(d),
        },
        tables=[
            Table("Group statistics", GROUP_COLUMNS, gt.to_dict("records")),
            Table(
                method,
                [
                    ("statistic", "t", "num2"),
                    ("df", "df", "num2"),
                    ("p", "p", "p"),
                    ("mean_diff", "Mean difference", "num2"),
                    ("ci_low", "CI low", "num2"),
                    ("ci_high", "CI high", "num2"),
                    ("cohen_d", "Cohen's d", "num2"),
                ],
                [values],
                note=f"{round(conf * 100)}% confidence interval of {a} − {b}.",
            ),
        ],
        checks=checks,
        alternatives=alternatives,
    )
    return {"report": report, "table": gt}
