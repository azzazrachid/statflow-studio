"""stats.equivalence - TOST equivalence test: is the difference small enough to call it negligible?

Two one-sided t-tests against the equivalence margin: H0: difference <= -margin and H0: difference >= margin.
The TOST p-value is the larger of the two; equivalence is concluded when the (1 - 2 alpha) confidence
interval of the difference lies entirely inside ±margin. A non-significant result does NOT show a difference.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sps

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats import assumptions
from statflow_core.stats.columns import require, two_groups
from statflow_core.stats.effects import d_magnitude
from statflow_core.stats.report import Table


def group_table(groups: dict[str, np.ndarray]) -> list[dict[str, Any]]:
    rows = []
    for name, x in groups.items():
        sd = float(np.std(x, ddof=1)) if len(x) > 1 else float("nan")
        rows.append({"group": name, "n": len(x), "mean": float(np.mean(x)), "sd": sd})
    return rows


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    outcome = require(df, params["outcome"], "outcome")
    group = require(df, params["group"], "grouping variable")
    margin = float(params["margin"])
    if not margin > 0:
        raise NodeError(
            "The equivalence margin must be greater than 0.",
            why="Equivalence means the difference is smaller than a margin you choose.",
            fix="Enter the smallest difference that would matter (for example 5 points).",
            code="margin",
        )
    alpha = float(params["alpha"])
    a, xa, b, xb = two_groups(df, outcome, group, params["first"], params["second"], ctx)
    na, nb = len(xa), len(xb)
    if na < 2 or nb < 2:
        raise NodeError(
            "Each group needs at least two values.",
            why="The uncertainty of the difference cannot be estimated from one value.",
            fix="Collect more data or merge small groups.",
            code="too_few",
        )
    diff = float(np.mean(xa) - np.mean(xb))
    va, vb = float(np.var(xa, ddof=1)), float(np.var(xb, ddof=1))
    welch = params["variant"] == "welch"
    if welch:
        se = math.sqrt(va / na + vb / nb)
        df_ = (va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    else:
        pooled = ((na - 1) * va + (nb - 1) * vb) / (na + nb - 2)
        se = math.sqrt(pooled * (1 / na + 1 / nb))
        df_ = na + nb - 2
    if not se > 0:
        raise NodeError(
            "Both groups are constant, so there is no uncertainty to test.",
            why="Every value is the same in each group.",
            fix="Check the outcome column: it may be a code, not a measurement.",
            code="no_variance",
        )
    t_lower = (diff + margin) / se
    t_upper = (diff - margin) / se
    p_lower = float(sps.t.sf(t_lower, df_))  # H0: difference <= -margin
    p_upper = float(sps.t.cdf(t_upper, df_))  # H0: difference >= margin
    p_tost = max(p_lower, p_upper)
    crit = float(sps.t.ppf(1 - alpha, df_))
    ci_low, ci_high = diff - crit * se, diff + crit * se
    pooled_sd = math.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2))
    d = diff / pooled_sd if pooled_sd > 0 else float("nan")
    equivalent = ci_low > -margin and ci_high < margin
    method = f"TOST equivalence test ({'Welch' if welch else 'Student'})"
    values = {
        "p_tost": p_tost,
        "p_lower": p_lower,
        "p_upper": p_upper,
        "mean_diff": diff,
        "se": se,
        "df": float(df_),
        "ci_low": ci_low,
        "ci_high": ci_high,
        "margin": margin,
        "cohen_d": float(d),
        "alpha": alpha,
        "ci_level": 1 - 2 * alpha,
    }
    groups = {a: xa, b: xb}
    rows = [
        {"test": f"difference > -{margin:g}", "t": t_lower, "p": p_lower},
        {"test": f"difference < {margin:g}", "t": t_upper, "p": p_upper},
    ]
    table = pd.DataFrame(rows)
    report = ctx.report(
        title=f"Equivalence of {outcome} between {a} and {b} (margin ±{margin:g})",
        method=method,
        values=values,
        template_values={
            "outcome": outcome,
            "group": group,
            "a": a,
            "b": b,
            "method": method,
            "margin": margin,
            "equivalent": equivalent,
            "alpha": alpha,
            "ci_level": 1 - 2 * alpha,
            "ci_pct": (1 - 2 * alpha) * 100,
            "mean_diff": diff,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "p_tost": p_tost,
            "p_lower": p_lower,
            "p_upper": p_upper,
            "se": se,
            "df": df_,
            "magnitude": d_magnitude(d),
        },
        tables=[
            Table(
                "Group statistics",
                [("group", "Group", "text"), ("n", "n", "int"), ("mean", "M", "num2"), ("sd", "SD", "num2")],
                group_table(groups),
            ),
            Table(
                "Two one-sided tests",
                [("test", "Hypothesis tested", "text"), ("t", "t", "num2"), ("p", "p", "p")],
                rows,
                note=f"TOST p = max of the two p-values = {p_tost:.4g}.",
            ),
        ],
        checks=[
            assumptions.normality(groups),
            assumptions.extreme_values(groups),
        ],
    )
    return {"report": report, "table": table}
