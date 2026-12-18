"""Column access with friendly errors, and group splitting in R's factor-level order."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.nodes.types import NodeContext, NodeError


def require(df: pd.DataFrame, column: str | None, label: str) -> str:
    if not column:
        raise NodeError(
            f"Choose the {label}.",
            why="This analysis needs it to run.",
            fix=f"Pick the {label} in the inspector.",
            code="missing_parameter",
        )
    if column not in df.columns:
        raise NodeError(
            f"Variable '{column}' not found.",
            why="The incoming data has no column with that name (it may have been renamed or removed).",
            fix=f"Pick the {label} again in the inspector.",
            code="unknown_column",
        )
    return column


def numeric(df: pd.DataFrame, column: str, label: str = "variable") -> pd.Series:
    s = df[column]
    if ptypes.is_bool_dtype(s):
        return s.astype(float)
    if ptypes.is_numeric_dtype(s):
        return s.astype(float)
    converted = pd.to_numeric(s, errors="coerce")
    if converted.notna().sum() == 0 or converted.notna().sum() < 0.5 * s.notna().sum():
        raise NodeError(
            f"'{column}' is not numeric, but the {label} must be a number.",
            why="Most of its values are text or categories.",
            fix="Choose a numeric variable, or use Convert types if the numbers were read as text.",
            code="not_numeric",
        )
    return converted.astype(float)


def level_order(s: pd.Series) -> list[Any]:
    """Group order: categorical order if defined, otherwise sorted values (R's factor() default)."""
    s = s.dropna()
    if isinstance(s.dtype, pd.CategoricalDtype):
        present = set(s.unique())
        return [c for c in s.cat.categories if c in present]
    values = list(pd.unique(s))
    try:
        return sorted(values)
    except TypeError:
        return sorted(values, key=str)


def complete(
    df: pd.DataFrame,
    columns: list[str],
    ctx: NodeContext | None = None,
    names: list[str] | None = None,
) -> pd.DataFrame:
    """Rows with no missing value in ``columns`` (listwise deletion), with a warning if rows were dropped.

    ``names`` are the user's column names when ``df`` uses internal ones (``y``, ``g``…), so the warning
    always speaks about the user's variables.
    """
    sub = df[columns]
    keep = sub.notna().all(axis=1)
    dropped = int((~keep).sum())
    if dropped and ctx is not None:
        shown = list(dict.fromkeys(names or columns))
        ctx.warn(f"{dropped} row(s) with missing values in {', '.join(shown)} were left out.")
    return df.loc[keep]


def split_groups(
    df: pd.DataFrame, outcome: str, group: str, ctx: NodeContext | None = None
) -> dict[str, np.ndarray]:
    y = numeric(df, outcome, "outcome")
    data = pd.DataFrame({"y": y, "g": df[group]})
    data = complete(data, ["y", "g"], ctx, [outcome, group])
    out: dict[str, np.ndarray] = {}
    for level in level_order(data["g"]):
        out[str(level)] = data.loc[data["g"] == level, "y"].to_numpy(dtype=float)
    return out


def two_groups(
    df: pd.DataFrame,
    outcome: str,
    group: str,
    first: str = "",
    second: str = "",
    ctx: NodeContext | None = None,
    alternative_node: str = "stats.anova_oneway",
) -> tuple[str, np.ndarray, str, np.ndarray]:
    groups = split_groups(df, outcome, group, ctx)
    names = list(groups)
    if first or second:
        wanted = [g for g in (first, second) if g]
        unknown = [g for g in wanted if g not in groups]
        if unknown:
            raise NodeError(
                f"Group '{unknown[0]}' does not exist in '{group}'.",
                why=f"The groups are: {', '.join(names)}.",
                fix="Pick the groups again in the inspector.",
                code="unknown_group",
            )
        if len(wanted) == 2:
            names = wanted
        elif len(names) == 2:  # one group chosen: put it first
            names = [wanted[0]] + [n for n in names if n != wanted[0]]
    if len(names) != 2:
        raise NodeError(
            f"'{group}' has {len(names)} groups, but this test compares exactly two.",
            why=f"The groups are: {', '.join(names[:8])}{'…' if len(names) > 8 else ''}.",
            fix="Choose the two groups to compare in the inspector, or use one-way ANOVA "
            "to compare all groups at once."
            if len(names) > 2
            else "Choose a grouping variable with two groups.",
            code="wrong_group_count",
        )
    a, b = names
    for n in (a, b):
        if len(groups[n]) < 2:
            raise NodeError(
                f"Group '{n}' has fewer than 2 values.",
                why="A comparison needs at least two values per group.",
                fix="Check the grouping variable and missing values.",
                code="too_few_values",
            )
    return a, groups[a], b, groups[b]


def paired_samples(
    df: pd.DataFrame, params: dict[str, Any], ctx: NodeContext | None = None
) -> tuple[str, np.ndarray, str, np.ndarray]:
    """Two matched samples, from two columns (wide) or outcome + time/condition + subject id (long)."""
    if params.get("layout", "two_columns") == "two_columns":
        a = require(df, params.get("first"), "first measurement")
        b = require(df, params.get("second"), "second measurement")
        data = pd.DataFrame({"a": numeric(df, a, "measurement"), "b": numeric(df, b, "measurement")})
        data = complete(data, ["a", "b"], ctx, [a, b])
        return a, data["a"].to_numpy(float), b, data["b"].to_numpy(float)
    outcome = require(df, params.get("outcome"), "outcome")
    group = require(df, params.get("group"), "condition (time) variable")
    subject = require(df, params.get("subject"), "subject (ID) variable")
    data = pd.DataFrame({"y": numeric(df, outcome, "outcome"), "g": df[group], "s": df[subject]})
    data = complete(data, ["y", "g", "s"], ctx, [outcome, group, subject])
    levels = [str(v) for v in level_order(data["g"])]
    data["g"] = data["g"].astype(str)
    first, second = params.get("level_first") or "", params.get("level_second") or ""
    chosen = [first, second] if first and second else levels
    if len(chosen) != 2 or any(c not in levels for c in chosen):
        raise NodeError(
            f"'{group}' has {len(levels)} conditions; a paired comparison needs exactly two.",
            why=f"The conditions are: {', '.join(levels[:8])}.",
            fix="Choose the two conditions to compare in the inspector.",
            code="wrong_group_count",
        )
    if data.duplicated(["s", "g"]).any():
        raise NodeError(
            f"Some subjects appear more than once in the same condition of '{group}'.",
            why="Each subject must have one value per condition to be paired.",
            fix="Check the subject ID variable, or aggregate repeated values first.",
            code="duplicate_pairs",
        )
    wide = data.pivot(index="s", columns="g", values="y")[chosen].dropna()
    unpaired = int(data["s"].nunique() - len(wide))
    if unpaired and ctx is not None:
        ctx.warn(f"{unpaired} subject(s) without a value in both conditions were left out.")
    return chosen[0], wide[chosen[0]].to_numpy(float), chosen[1], wide[chosen[1]].to_numpy(float)


def item_frame(df: pd.DataFrame, items: list[str], ctx: NodeContext, minimum: int = 2) -> pd.DataFrame:
    """Questionnaire items as numbers with complete rows only; reports how many respondents were dropped."""
    if len(items) < minimum:
        raise NodeError(
            f"Choose at least {minimum} items.",
            why="A scale is built from several questions.",
            fix="Pick the items (questions) that belong to the scale in the inspector.",
            code="too_few_items",
        )
    for c in items:
        require(df, c, "items")
    data = pd.DataFrame({c: numeric(df, c, "item") for c in items})
    constant = [c for c in items if data[c].nunique(dropna=True) < 2]
    if constant:
        raise NodeError(
            f"Item(s) with the same answer everywhere: {', '.join(constant)}.",
            why="An item that does not vary carries no information about the scale.",
            fix="Remove these items from the list.",
            code="constant_variable",
        )
    complete_rows = data.dropna()
    dropped = len(data) - len(complete_rows)
    if dropped:
        ctx.warn(f"{dropped} respondent(s) with a missing answer were left out (complete answers only).")
    return complete_rows
