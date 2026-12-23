"""stats.multiverse - one group comparison under every defensible choice, to see if the conclusion survives.

Each specification is a real test on the same data: Welch or Student t-test, Mann-Whitney, without extreme
values, on a log scale, or adjusted for a covariate. A conclusion that flips between them is fragile and
must be reported as such; this is a sensitivity check, not a way to pick the significant result.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sps

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import require
from statflow_core.stats.report import Table


def cohen_d(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return float("nan")
    pooled = math.sqrt(((na - 1) * np.var(a, ddof=1) + (nb - 1) * np.var(b, ddof=1)) / (na + nb - 2))
    return float((np.mean(a) - np.mean(b)) / pooled) if pooled > 0 else float("nan")


def ttest(a: np.ndarray, b: np.ndarray, equal_var: bool) -> tuple[float, float]:
    if len(a) < 2 or len(b) < 2:
        return float("nan"), float("nan")
    res = sps.ttest_ind(a, b, equal_var=equal_var)
    return float(res.pvalue), float(np.mean(a) - np.mean(b))


def without_extremes(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    def keep(x: np.ndarray) -> np.ndarray:
        if len(x) < 3:
            return x
        return x[np.abs(x - np.mean(x)) <= 3 * np.std(x, ddof=1)]

    return keep(a), keep(b)


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    outcome = require(df, params["outcome"], "outcome")
    group = require(df, params["group"], "grouping variable")
    covariate = params.get("covariate") or ""
    alpha = float(params.get("alpha", 0.05))
    data = df[[outcome, group] + ([covariate] if covariate else [])].copy()
    data[outcome] = pd.to_numeric(data[outcome], errors="coerce")
    data = data.dropna(subset=[outcome, group])
    levels = [str(v) for v in pd.unique(data[group].astype(str))]
    if len(levels) != 2:
        raise NodeError(
            f"'{group}' has {len(levels)} groups - the multiverse compares exactly two.",
            why="Each specification must be a two-group comparison.",
            fix="Filter or recode the data to two groups first.",
            code="two_groups",
        )
    a, b = levels
    xa = data.loc[data[group].astype(str) == a, outcome].to_numpy(float)
    xb = data.loc[data[group].astype(str) == b, outcome].to_numpy(float)
    rows: list[dict[str, Any]] = []

    def add(key: str, label: str, p: float, estimate: float, effect: float, n: int) -> None:
        rows.append(
            {
                "spec": key,
                "label": label,
                "n": n,
                "estimate": estimate,
                "effect": effect,
                "p": p,
                "significant": bool(p < alpha) if not math.isnan(p) else False,
            }
        )

    p, est = ttest(xa, xb, equal_var=False)
    add("welch", "Welch t-test", p, est, cohen_d(xa, xb), len(xa) + len(xb))
    p, est = ttest(xa, xb, equal_var=True)
    add("student", "Student t-test (equal variances)", p, est, cohen_d(xa, xb), len(xa) + len(xb))
    u = sps.mannwhitneyu(xa, xb, alternative="two-sided")
    r = 2 * float(u.statistic) / (len(xa) * len(xb)) - 1 if len(xa) and len(xb) else float("nan")
    add(
        "mann_whitney",
        "Mann–Whitney U",
        float(u.pvalue),
        float(np.median(xa) - np.median(xb)),
        float(r),
        len(xa) + len(xb),
    )
    ka, kb = without_extremes(xa, xb)
    if len(ka) >= 3 and len(kb) >= 3 and (len(ka) < len(xa) or len(kb) < len(xb)):
        p, est = ttest(ka, kb, equal_var=False)
        add("no_outliers", "Welch without extreme values (±3 SD)", p, est, cohen_d(ka, kb), len(ka) + len(kb))
    if xa.min() > 0 and xb.min() > 0:
        p, est = ttest(np.log(xa), np.log(xb), equal_var=False)
        add("log", "Welch on the log scale", p, est, cohen_d(np.log(xa), np.log(xb)), len(xa) + len(xb))
    if covariate:
        from statflow_core.stats.models import design_matrix, fit_ols

        sub = data.dropna(subset=[covariate])
        categorical = [group] + ([covariate] if not pd.api.types.is_numeric_dtype(sub[covariate]) else [])
        design = design_matrix(sub, [group, covariate], categorical)
        fitted = fit_ols(sub[outcome].to_numpy(float), design)
        index = design.source.index(group)
        p = float(fitted["res"].pvalues[index])
        add(
            "ancova",
            f"Adjusted for {covariate} (ANCOVA)",
            p,
            float(np.mean(xa) - np.mean(xb)),
            cohen_d(xa, xb),
            len(sub),
        )

    usable = [r for r in rows if not math.isnan(r["p"])]
    if not usable:
        raise NodeError(
            "No specification could be computed: each group needs at least two values.",
            why="Every test needs more than one observation per group.",
            fix="Check the outcome column and the groups.",
            code="too_few_values",
        )
    n_sig = sum(1 for r in usable if r["significant"])
    stable = n_sig == 0 or n_sig == len(usable)
    min_p = min(r["p"] for r in usable)
    max_p = max(r["p"] for r in usable)
    disagree = [
        {"label": r["label"], "p": r["p"]} for r in usable if r["significant"] != usable[0]["significant"]
    ]
    values: dict[str, Any] = {f"p_{r['spec']}": r["p"] for r in usable}
    values.update(
        {
            "n_specs": len(usable),
            "n_sig": n_sig,
            "min_p": min_p,
            "max_p": max_p,
            "alpha": alpha,
            "welch_p": usable[0]["p"],
        }
    )
    table = pd.DataFrame(
        [
            {
                "specification": r["label"],
                "n": r["n"],
                "estimate": r["estimate"],
                "effect": r["effect"],
                "p": r["p"],
                "significant": "yes" if r["significant"] else "no",
            }
            for r in usable
        ]
    )
    report = ctx.report(
        title=f"Does the conclusion on {outcome} by {group} survive?",
        method="Multiverse / sensitivity analysis",
        values=values,
        template_values={
            "outcome": outcome,
            "group": group,
            "a": a,
            "b": b,
            "covariate": covariate,
            "has_covariate": bool(covariate),
            "n": len(usable),
            "n_sig": n_sig,
            "stable": stable,
            "min_p": min_p,
            "max_p": max_p,
            "alpha": alpha,
            "disagree": disagree,
        },
        tables=[
            Table(
                "Specifications",
                [
                    ("specification", "Specification", "text"),
                    ("n", "n", "int"),
                    ("estimate", "Estimate", "num2"),
                    ("effect", "Effect size", "num2"),
                    ("p", "p", "p"),
                    ("significant", f"p < {alpha}", "text"),
                ],
                table.to_dict("records"),
                note="Every row is the same comparison, computed differently.",
            )
        ],
    )
    return {"report": report, "table": table}
