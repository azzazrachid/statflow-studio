"""stats.anova_oneway — classic or Welch one-way ANOVA, η², ω², Tukey HSD or Games–Howell."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats import assumptions, posthoc
from statflow_core.stats.apa import num, significant
from statflow_core.stats.columns import require, split_groups
from statflow_core.stats.effects import eta_magnitude
from statflow_core.stats.report import Table


def welch_anova(groups: list[np.ndarray]) -> tuple[float, float, float, float]:
    """Welch (1951) F, df1, df2, p — same formula as R's oneway.test(var.equal = FALSE)."""
    k = len(groups)
    n = np.array([len(g) for g in groups], float)
    m = np.array([g.mean() for g in groups])
    w = n / np.array([g.var(ddof=1) for g in groups])
    mw = float(np.sum(w * m) / np.sum(w))
    a = float(np.sum(w * (m - mw) ** 2)) / (k - 1)
    tmp = float(np.sum((1 - w / np.sum(w)) ** 2 / (n - 1)))
    b = 1 + 2 * (k - 2) / (k**2 - 1) * tmp
    f = a / b
    df2 = (k**2 - 1) / (3 * tmp)
    return f, float(k - 1), df2, float(stats.f.sf(f, k - 1, df2))


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    outcome = require(df, params["outcome"], "outcome")
    group = require(df, params["group"], "grouping variable")
    groups = split_groups(df, outcome, group, ctx)
    small = [g for g, x in groups.items() if len(x) < 2]
    for g in small:
        ctx.warn(f"Group '{g}' has fewer than 2 values and was left out.")
        groups.pop(g)
    if len(groups) < 2:
        raise NodeError(
            f"'{group}' needs at least two groups with 2 or more values.",
            why=f"Found {len(groups)} usable group(s).",
            fix="Choose another grouping variable.",
            code="wrong_group_count",
        )
    arrays = list(groups.values())
    if any(np.var(x, ddof=1) == 0 for x in arrays) and params["variant"] != "classic":
        ctx.warn("A group has no variation; Welch's ANOVA is not possible, the classic F-test is used.")
    k = len(arrays)
    n_total = sum(len(x) for x in arrays)
    grand = np.concatenate(arrays).mean()
    ss_b = float(sum(len(x) * (x.mean() - grand) ** 2 for x in arrays))
    ss_w = float(sum(np.sum((x - x.mean()) ** 2) for x in arrays))
    ms_w = ss_w / (n_total - k)
    var_check = assumptions.equal_variances(
        groups, required=params["variant"] == "classic", alternative="Welch's ANOVA"
    )
    unequal = float(stats.levene(*arrays, center="median").pvalue) < 0.05
    variant = params["variant"]
    if variant == "auto":
        variant = "welch" if unequal and all(np.var(x, ddof=1) > 0 for x in arrays) else "classic"
        var_check = assumptions.equal_variances(groups, required=False)
    if variant == "welch" and any(np.var(x, ddof=1) == 0 for x in arrays):
        variant = "classic"
    if variant == "classic":
        res = stats.f_oneway(*arrays)
        f, df1, df2, p = float(res.statistic), float(k - 1), float(n_total - k), float(res.pvalue)
        method = "One-way ANOVA"
    else:
        f, df1, df2, p = welch_anova(arrays)
        method = "Welch's ANOVA"
    values: dict[str, Any] = {
        "statistic": f,
        "df1": df1,
        "df2": df2,
        "p": p,
        "k": k,
        "n": n_total,
        "eta_sq": ss_b / (ss_b + ss_w),
        "omega_sq": (ss_b - (k - 1) * ms_w) / (ss_b + ss_w + ms_w),
        "ss_between": ss_b,
        "ss_within": ss_w,
    }
    ph = params["post_hoc"]
    if ph == "auto":
        ph = "games_howell" if variant == "welch" else "tukey"
    comparisons: list[dict[str, Any]] = []
    if ph == "tukey":
        comparisons = posthoc.tukey_hsd(groups)
    elif ph == "games_howell":
        comparisons = posthoc.games_howell(groups)
    for c in comparisons:
        for key in ("diff", "ci_low", "ci_high", "p_adj"):
            values[f"posthoc.{c['comparison']}.{key}"] = c[key]
    sig_pairs = [c["comparison"].replace("-", " vs ") for c in comparisons if c["p_adj"] < 0.05]
    posthoc_name = {"tukey": "Tukey HSD", "games_howell": "Games–Howell"}.get(ph, "")
    gstats = [
        {"group": g, "n": len(x), "mean": x.mean(), "sd": np.std(x, ddof=1) if len(x) > 1 else None}
        for g, x in groups.items()
    ]
    checks = [
        assumptions.normality(groups, "the Kruskal–Wallis test"),
        var_check,
        assumptions.extreme_values(groups),
    ]
    alternatives = []
    if checks[0].status == "red":
        alternatives.append(
            {
                "node": "stats.kruskal_wallis",
                "label": "Kruskal–Wallis test",
                "params": {"outcome": outcome, "group": group},
                "reason": checks[0].detail,
            }
        )
    if checks[1].status == "red":
        alternatives.append(
            {
                "node": "stats.anova_oneway",
                "label": "Welch's ANOVA",
                "params": {"outcome": outcome, "group": group, "variant": "welch"},
                "reason": checks[1].detail,
            }
        )
    tables = [
        Table(
            "Group statistics",
            [("group", "Group", "text"), ("n", "n", "int"), ("mean", "M", "num2"), ("sd", "SD", "num2")],
            gstats,
        ),
        Table(
            method,
            [
                ("statistic", "F", "num2"),
                ("df1", "df₁", "int"),
                ("df2", "df₂", "num2"),
                ("p", "p", "p"),
                ("eta_sq", "η²", "bounded"),
                ("omega_sq", "ω²", "bounded"),
            ],
            [values],
        ),
    ]
    if comparisons:
        tables.append(
            Table(
                f"Post hoc comparisons ({posthoc_name})",
                [
                    ("comparison", "Comparison", "text"),
                    ("diff", "Difference", "num2"),
                    ("ci_low", "CI low", "num2"),
                    ("ci_high", "CI high", "num2"),
                    ("p_adj", "p (adjusted)", "p"),
                ],
                comparisons,
                note="Difference = second-named group minus first-named group; "
                "95% family-wise confidence intervals.",
            )
        )
    import pandas as pd

    gt = pd.DataFrame(gstats)
    report = ctx.report(
        title=f"{outcome} by {group}",
        method=method,
        values=values,
        template_values={
            "outcome": outcome,
            "group": group,
            "method": method,
            "significant": significant(p),
            "magnitude": eta_magnitude(values["eta_sq"]),
            "posthoc_name": posthoc_name,
            "pairs": ", ".join(sig_pairs[:4]) if significant(p) else "",
            "means": "; ".join(f"{g['group']} {num(g['mean'])}" for g in gstats),
            "n_sig": len(sig_pairs),
            "n_pairs": len(comparisons),
        },
        tables=tables,
        checks=checks,
        alternatives=alternatives,
    )
    return {"report": report, "table": gt}
