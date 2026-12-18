"""stats.kruskal_wallis — Kruskal–Wallis H (tie-corrected), ε², Dunn's post hoc with Holm/Bonferroni."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats import posthoc
from statflow_core.stats.apa import num, significant
from statflow_core.stats.columns import require, split_groups
from statflow_core.stats.effects import eta_magnitude
from statflow_core.stats.nonparametric import dunn
from statflow_core.stats.report import Table


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    outcome = require(df, params["outcome"], "outcome")
    group = require(df, params["group"], "grouping variable")
    groups = {g: x for g, x in split_groups(df, outcome, group, ctx).items() if len(x) > 0}
    if len(groups) < 2:
        raise NodeError(
            f"'{group}' needs at least two groups.",
            why=f"Found {len(groups)}.",
            fix="Choose another grouping variable.",
            code="wrong_group_count",
        )
    res = stats.kruskal(*groups.values())
    n = sum(len(x) for x in groups.values())
    values: dict[str, Any] = {
        "statistic": float(res.statistic),
        "df": float(len(groups) - 1),
        "p": float(res.pvalue),
        "n": n,
        "k": len(groups),
        "epsilon_sq": float(res.statistic) / (n - 1),
    }
    comparisons: list[dict[str, Any]] = []
    if params["post_hoc"] == "dunn":
        comparisons = dunn(groups)
        for c, padj in zip(
            comparisons, posthoc.adjust_p([c["p"] for c in comparisons], params["adjust"]), strict=True
        ):
            c["comparison"] = f"{c['b']}-{c['a']}"
            c["p_adj"] = padj
            values[f"posthoc.{c['comparison']}.z"] = c["z"]
            values[f"posthoc.{c['comparison']}.p_adj"] = padj
    sig = [c["comparison"].replace("-", " vs ") for c in comparisons if c["p_adj"] < 0.05]
    meds = [
        {"group": g, "n": len(x), "median": float(np.median(x)), "mean_rank": None} for g, x in groups.items()
    ]
    ranks = stats.rankdata(np.concatenate(list(groups.values())))
    start = 0
    for m, x in zip(meds, groups.values(), strict=True):
        m["mean_rank"] = float(ranks[start : start + len(x)].mean())
        start += len(x)
    tables = [
        Table(
            "Groups",
            [
                ("group", "Group", "text"),
                ("n", "n", "int"),
                ("median", "Mdn", "num2"),
                ("mean_rank", "Mean rank", "num2"),
            ],
            meds,
        ),
        Table(
            "Kruskal–Wallis test",
            [
                ("statistic", "H", "num2"),
                ("df", "df", "int"),
                ("p", "p", "p"),
                ("epsilon_sq", "ε²", "bounded"),
            ],
            [values],
        ),
    ]
    if comparisons:
        tables.append(
            Table(
                f"Dunn's comparisons ({params['adjust']} correction)",
                [
                    ("comparison", "Comparison", "text"),
                    ("z", "z", "num2"),
                    ("p", "p", "p"),
                    ("p_adj", "p (adjusted)", "p"),
                ],
                comparisons,
            )
        )
    report = ctx.report(
        title=f"{outcome} by {group} (ranks)",
        method="Kruskal–Wallis test",
        values=values,
        template_values={
            "outcome": outcome,
            "group": group,
            "significant": significant(values["p"]),
            "magnitude": eta_magnitude(values["epsilon_sq"]),
            "adjust": params["adjust"],
            "pairs": ", ".join(sig[:4]) if significant(values["p"]) else "",
            "medians": "; ".join(f"{m['group']} {num(m['median'])}" for m in meds),
            "n_sig": len(sig),
            "n_pairs": len(comparisons),
        },
        tables=tables,
    )
    return {"report": report}
