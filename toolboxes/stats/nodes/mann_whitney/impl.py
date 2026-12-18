"""stats.mann_whitney — Wilcoxon rank-sum / Mann–Whitney test with rank-biserial correlation."""

from __future__ import annotations

from typing import Any

import numpy as np

from statflow_core.nodes.types import NodeContext
from statflow_core.stats import assumptions
from statflow_core.stats.apa import significant
from statflow_core.stats.columns import require, two_groups
from statflow_core.stats.effects import r_magnitude
from statflow_core.stats.nonparametric import mann_whitney
from statflow_core.stats.report import Table


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    outcome = require(df, params["outcome"], "outcome")
    group = require(df, params["group"], "grouping variable")
    a, xa, b, xb = two_groups(df, outcome, group, params["first"], params["second"], ctx)
    res = mann_whitney(xa, xb, params["alternative"], params["method"], params["continuity"])
    n1, n2 = len(xa), len(xb)
    values = {
        "statistic": res.statistic,
        "p": res.p,
        "z": res.z,
        "n_a": n1,
        "n_b": n2,
        "median_a": float(np.median(xa)),
        "median_b": float(np.median(xb)),
        "rank_biserial": 2 * res.statistic / (n1 * n2) - 1,
        "prob_superiority": res.statistic / (n1 * n2),
    }
    if res.method != "exact" and params["method"] == "auto":
        ctx.warn("There are tied values, so the p-value uses the normal approximation (as R before 4.4).")
    report = ctx.report(
        title=f"{outcome} by {group}: {a} vs {b}",
        method="Mann–Whitney test",
        values=values,
        template_values={
            "outcome": outcome,
            "a": a,
            "b": b,
            "significant": significant(res.p),
            "magnitude": r_magnitude(values["rank_biserial"]),
            "method_used": res.method,
            "correction_used": res.method != "exact" and params["continuity"],
        },
        tables=[
            Table(
                "Groups",
                [("group", "Group", "text"), ("n", "n", "int"), ("median", "Mdn", "num2")],
                [
                    {"group": a, "n": n1, "median": values["median_a"]},
                    {"group": b, "n": n2, "median": values["median_b"]},
                ],
            ),
            Table(
                "Mann–Whitney test",
                [
                    ("statistic", "W", "num2"),
                    ("z", "z", "num2"),
                    ("p", "p", "p"),
                    ("rank_biserial", "r_rb", "bounded"),
                ],
                [values],
            ),
        ],
        checks=[assumptions.extreme_values({a: xa, b: xb})],
    )
    return {"report": report}
