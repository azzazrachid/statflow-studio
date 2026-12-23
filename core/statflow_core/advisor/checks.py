"""Assumption checks run by the Method Advisor on the user's data (ids from knowledge/assumptions.yaml).

Each function takes the data and the plan and returns a ``Check``. They reuse the same statistical checks
as the analysis nodes, so the advisor's traffic lights agree with what the node will report.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd
from scipy.stats.contingency import expected_freq

from statflow_core.advisor.plan import Plan
from statflow_core.stats import assumptions as A
from statflow_core.stats.report import Check

CheckFn = Callable[[pd.DataFrame, Plan], Check]


def _num(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce")


def _groups(df: pd.DataFrame, plan: Plan) -> dict[str, np.ndarray]:
    data = pd.DataFrame({"y": _num(df, plan.outcome), "g": df[plan.group]}).dropna()
    return {str(k): v["y"].to_numpy(float) for k, v in data.groupby("g", observed=True, sort=True)}


def _differences(df: pd.DataFrame, plan: Plan) -> np.ndarray:
    d = pd.DataFrame({"a": _num(df, plan.first), "b": _num(df, plan.second)}).dropna()
    return (d["b"] - d["a"]).to_numpy(float)


def independence(df: pd.DataFrame, plan: Plan) -> Check:
    return Check(
        "independence",
        "Independent observations",
        "grey",
        "This cannot be checked from the data: each row should be a different person, measured once.",
    )


def normality_groups(df: pd.DataFrame, plan: Plan) -> Check:
    return A.normality(_groups(df, plan))


def normality_outcome(df: pd.DataFrame, plan: Plan) -> Check:
    return A.normality({plan.outcome: _num(df, plan.outcome).dropna().to_numpy(float)})


def normality_differences(df: pd.DataFrame, plan: Plan) -> Check:
    c = A.normality({"differences": _differences(df, plan)}, what="differences")
    c.id = "normality_differences"
    c.label = "Normal differences"
    return c


def normality_pair(df: pd.DataFrame, plan: Plan) -> Check:
    cols = [plan.outcome, *plan.predictors[:1]]
    data = pd.DataFrame({c: _num(df, c) for c in cols}).dropna()
    c = A.normality({col: data[col].to_numpy(float) for col in cols})
    c.id = "normality_pair"
    c.label = "Roughly normal variables"
    return c


def extreme_values_groups(df: pd.DataFrame, plan: Plan) -> Check:
    return A.extreme_values(_groups(df, plan))


def extreme_values_pair(df: pd.DataFrame, plan: Plan) -> Check:
    cols = [plan.outcome, *plan.predictors[:1]]
    c = A.extreme_values({col: _num(df, col).dropna().to_numpy(float) for col in cols})
    if c.status == "amber":  # for a correlation a few extreme points matter more than for averages
        c.status = "red"
        c.fix = "Use Spearman's rank correlation, which is not driven by extreme points."
    return c


def extreme_values_differences(df: pd.DataFrame, plan: Plan) -> Check:
    return A.extreme_values({"differences": _differences(df, plan)})


def min_group_size(df: pd.DataFrame, plan: Plan) -> Check:
    groups = _groups(df, plan)
    if not groups:
        return Check(
            "min_group_size", "Enough cases per group", "red", "No complete rows for these variables."
        )
    smallest = min(groups, key=lambda g: len(groups[g]))
    n = len(groups[smallest])
    detail = "Group sizes: " + ", ".join(f"{g} {len(v)}" for g, v in groups.items()) + "."
    if n < 5:
        return Check(
            "min_group_size",
            "Enough cases per group",
            "red",
            detail + f" '{smallest}' is too small.",
            "Merge small groups with Recode, or collect more data.",
        )
    if n < 10:
        return Check(
            "min_group_size",
            "Enough cases per group",
            "amber",
            detail + " Small groups give imprecise results.",
        )
    return Check("min_group_size", "Enough cases per group", "green", detail)


def expected_counts(df: pd.DataFrame, plan: Plan) -> Check:
    table = pd.crosstab(df[plan.group], df[plan.outcome])
    if table.shape[0] < 2 or table.shape[1] < 2:
        return Check(
            "expected_counts", "Enough data per cell", "red", "Each variable needs at least two categories."
        )
    c = A.expected_counts(expected_freq(table.to_numpy()))
    if c.status == "red" and table.shape == (2, 2):
        c.status = "amber"
        c.detail += " For a 2 × 2 table StatFlow uses Fisher's exact test automatically."
        c.fix = ""
    return c


def _n_coefficients(df: pd.DataFrame, plan: Plan) -> int:
    k = 0
    for p in plan.predictors:
        s = df[p]
        k += 1 if pd.api.types.is_numeric_dtype(s) else max(1, s.dropna().nunique() - 1)
    return max(k, 1)


def sample_size_regression(df: pd.DataFrame, plan: Plan) -> Check:
    n = int(df[[plan.outcome, *plan.predictors]].dropna().shape[0])
    k = _n_coefficients(df, plan)
    per = n / k
    detail = f"{n} complete rows for {k} coefficient(s): {per:.1f} per coefficient."
    status = "green" if per >= 10 else "amber" if per >= 5 else "red"
    fix = "" if status == "green" else "Use fewer predictors or collect more data."
    return Check("sample_size_regression", "Enough cases per predictor", status, detail, fix)  # type: ignore[arg-type]


def events_per_variable(df: pd.DataFrame, plan: Plan) -> Check:
    y = df[[plan.outcome, *plan.predictors]].dropna()[plan.outcome]
    counts = y.value_counts()
    if len(counts) != 2:
        return Check(
            "events_per_variable",
            "Enough events per predictor",
            "red",
            f"The outcome must have exactly two values; '{plan.outcome}' has {len(counts)}.",
        )
    epv = counts.min() / _n_coefficients(df, plan)
    status = "green" if epv >= 10 else "amber" if epv >= 5 else "red"
    return Check(
        "events_per_variable",
        "Enough events per predictor",
        status,  # type: ignore[arg-type]
        f"{counts.min()} cases of the rarer outcome: {epv:.1f} per coefficient "
        "(10 or more is a common guideline).",
        "" if status == "green" else "Use fewer predictors.",
    )


def multicollinearity(df: pd.DataFrame, plan: Plan) -> Check:
    from statflow_core.stats.models import design_matrix, vif

    if len(plan.predictors) < 2:
        return Check("multicollinearity", "Predictors not overlapping", "green", "Only one predictor.")
    data = df[[plan.outcome, *plan.predictors]].dropna()
    cats = [p for p in plan.predictors if not pd.api.types.is_numeric_dtype(data[p])]
    try:
        design = design_matrix(data, plan.predictors, cats)
        values = [v for v in vif(design.X)[1:] if v is not None]
    except Exception as exc:  # singular designs are reported by the node itself
        return Check(
            "multicollinearity", "Predictors not overlapping", "grey", f"Could not compute VIF ({exc})."
        )
    worst = max(values, default=1.0)
    status = "green" if worst < 5 else "amber" if worst < 10 else "red"
    return Check(
        "multicollinearity",
        "Predictors not overlapping",
        status,  # type: ignore[arg-type]
        f"Largest VIF = {worst:.2f} (below 5 is fine, above 10 is a problem).",
        "" if status == "green" else "Remove or combine predictors that measure the same thing.",
    )


def items_numeric(df: pd.DataFrame, plan: Plan) -> Check:
    cols = plan.items or plan.variables
    bad = [c for c in cols if not pd.api.types.is_numeric_dtype(df[c])]
    if bad:
        return Check(
            "items_numeric",
            "Numeric items",
            "red",
            "Not stored as numbers: " + ", ".join(bad) + ".",
            "Convert the answers to numbers (Recode or Convert types) first.",
        )
    return Check("items_numeric", "Numeric items", "green", f"{len(cols)} numeric items.")


def sample_size_efa(df: pd.DataFrame, plan: Plan) -> Check:
    cols = plan.items or plan.variables
    n = int(df[cols].dropna().shape[0])
    need = max(100, 5 * len(cols))
    status = "green" if n >= need else "amber" if n >= 50 else "red"
    return Check(
        "sample_size_efa",
        "Enough respondents",
        status,  # type: ignore[arg-type]
        f"{n} complete respondents for {len(cols)} {'items' if plan.items else 'variables'} "
        f"(guideline: at least {need}).",
        "" if status == "green" else "Interpret the factors with caution.",
    )


CHECKS: dict[str, CheckFn] = {
    "independence": independence,
    "normality_groups": normality_groups,
    "normality_outcome": normality_outcome,
    "normality_differences": normality_differences,
    "normality_pair": normality_pair,
    "extreme_values_groups": extreme_values_groups,
    "extreme_values_pair": extreme_values_pair,
    "extreme_values_differences": extreme_values_differences,
    "min_group_size": min_group_size,
    "expected_counts": expected_counts,
    "sample_size_regression": sample_size_regression,
    "events_per_variable": events_per_variable,
    "multicollinearity": multicollinearity,
    "items_numeric": items_numeric,
    "sample_size_efa": sample_size_efa,
}
