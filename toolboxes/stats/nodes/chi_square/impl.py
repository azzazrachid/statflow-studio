"""stats.chi_square — Pearson chi-square test of independence, Cramér's V, Fisher's exact test (2 × 2)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy import stats
from scipy.stats.contingency import odds_ratio

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats import assumptions
from statflow_core.stats.apa import significant
from statflow_core.stats.columns import require
from statflow_core.stats.contingency import contingency
from statflow_core.stats.effects import v_magnitude
from statflow_core.stats.report import Table


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    row = require(df, params["row"], "first categorical variable")
    column = require(df, params["column"], "second categorical variable")
    weight = params.get("weight") or ""
    if weight:
        require(df, weight, "counts column")
    tab = contingency(df, row, column, weight, ctx)
    obs = tab.to_numpy(float)
    if obs.shape[0] < 2 or obs.shape[1] < 2:
        raise NodeError(
            "The table needs at least 2 rows and 2 columns.",
            why=f"'{row}' has {obs.shape[0]} and '{column}' has {obs.shape[1]} categories.",
            fix="Choose variables with two or more categories each.",
            code="table_too_small",
        )
    if (obs.sum(axis=0) == 0).any() or (obs.sum(axis=1) == 0).any():
        raise NodeError(
            "A category has no observations.",
            why="Empty rows or columns make the test impossible.",
            fix="Remove the empty category with Filter or Recode.",
            code="empty_category",
        )
    n = float(obs.sum())
    is2x2 = obs.shape == (2, 2)
    correction = bool(params["correction"]) and is2x2
    chi = stats.chi2_contingency(obs, correction=correction)
    expected = chi.expected_freq
    uncorrected = stats.chi2_contingency(obs, correction=False).statistic
    df_star = min(obs.shape) - 1
    v = math.sqrt(uncorrected / (n * df_star))
    check = assumptions.expected_counts(expected)
    values: dict[str, Any] = {
        "statistic": float(chi.statistic),
        "df": float(chi.dof),
        "p": float(chi.pvalue),
        "n": n,
        "cramers_v": v,
        "fisher_p": None,
        "odds_ratio": None,
    }
    want_fisher = params["exact"] == "always" or (params["exact"] == "auto" and check.status != "green")
    if want_fisher and is2x2:
        values["fisher_p"] = float(stats.fisher_exact(obs).pvalue)
        values["odds_ratio"] = float(odds_ratio(obs.astype(int), kind="conditional").statistic)
    elif params["exact"] == "always":
        ctx.warn(
            "Fisher's exact test is available for 2 × 2 tables only; merge categories with Recode to use it."
        )
    resid = (obs - expected) / np.sqrt(expected)
    i, j = np.unravel_index(np.argmax(np.abs(resid)), resid.shape)
    biggest = {
        "row": str(tab.index[i]),
        "col": str(tab.columns[j]),
        "obs": int(obs[i, j]),
        "exp": float(expected[i, j]),
    }
    counts_rows = []
    for r_i, r_name in enumerate(tab.index):
        rec: dict[str, Any] = {row: r_name}
        for c_j, c_name in enumerate(tab.columns):
            rec[c_name] = obs[r_i, c_j]
            rec[f"{c_name} (expected)"] = expected[r_i, c_j]
        counts_rows.append(rec)
    count_cols = [(row, row, "text")] + [(c, c, "int") for c in tab.columns] + [("total", "Total", "int")]
    for rec, total in zip(counts_rows, obs.sum(axis=1), strict=True):
        rec["total"] = total
    test_cols = [
        ("statistic", "χ²", "num2"),
        ("df", "df", "int"),
        ("p", "p", "p"),
        ("n", "N", "int"),
        ("cramers_v", "Cramér's V", "bounded"),
    ]
    if values["fisher_p"] is not None:
        test_cols += [("fisher_p", "Fisher p", "p"), ("odds_ratio", "Odds ratio", "num2")]
    out_table = tab.copy()
    out_table.insert(0, row, tab.index)
    report = ctx.report(
        title=f"{row} × {column}",
        method="Chi-square test of independence",
        values=values,
        template_values={
            "row": row,
            "column": column,
            "significant": significant(values["p"]),
            "magnitude": v_magnitude(v, df_star),
            "biggest": biggest,
            "correction_used": correction,
        },
        tables=[
            Table("Observed counts", count_cols, counts_rows),
            Table("Chi-square test", test_cols, [values]),
        ],
        checks=[check],
        alternatives=[],
    )
    return {"report": report, "table": out_table.reset_index(drop=True)}
