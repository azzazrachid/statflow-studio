"""explore.describe — descriptive statistics for numeric variables.

Definitions (documented so results can be checked by hand):
- sd: sample standard deviation (n − 1 denominator)
- se: sd / sqrt(n)
- quartiles: linear interpolation, Hyndman & Fan type 7 (default in R and Excel's QUARTILE.INC)
- skewness: adjusted Fisher–Pearson G1 (same as SPSS, Excel SKEW)
- kurtosis: excess kurtosis G2 (same as SPSS, Excel KURT)
- confidence interval of the mean (optional): mean ± t(1 − α/2, n − 1) · se (R: t.test(x)$conf.int)
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes
from scipy import stats

from statflow_core.nodes.types import NodeContext, NodeError

COLUMNS = [
    "variable",
    "n",
    "missing",
    "mean",
    "sd",
    "se",
    "min",
    "q1",
    "median",
    "q3",
    "max",
    "skewness",
    "kurtosis",
]


def _nan_to_none(x: float) -> float | None:
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def describe_series(name: str, s: pd.Series) -> dict[str, Any]:
    x = pd.to_numeric(s, errors="coerce").astype(float)
    valid = x.dropna()
    n = int(valid.shape[0])
    row: dict[str, Any] = {"variable": name, "n": n, "missing": int(x.isna().sum())}
    if n == 0:
        row.update(dict.fromkeys(COLUMNS[3:]))
        return row
    sd = float(valid.std(ddof=1)) if n > 1 else float("nan")
    row.update(
        mean=float(valid.mean()),
        sd=sd,
        se=sd / math.sqrt(n) if n > 1 else float("nan"),
        min=float(valid.min()),
        q1=float(np.quantile(valid, 0.25)),
        median=float(np.quantile(valid, 0.5)),
        q3=float(np.quantile(valid, 0.75)),
        max=float(valid.max()),
        skewness=float(valid.skew()) if n > 2 else float("nan"),
        kurtosis=float(valid.kurt()) if n > 3 else float("nan"),
    )
    return {k: (_nan_to_none(v) if isinstance(v, float) else v) for k, v in row.items()}


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df: pd.DataFrame = inputs["table"]
    requested: list[str] = params.get("columns") or []
    if requested:
        missing = [c for c in requested if c not in df.columns]
        if missing:
            raise NodeError(
                f"Variable(s) not found: {', '.join(missing)}",
                why="The incoming data has no column with that name.",
                fix="Pick the variables again in the inspector.",
                code="unknown_column",
            )
        non_numeric = [c for c in requested if not ptypes.is_numeric_dtype(df[c])]
        for c in non_numeric:
            ctx.warn(f"'{c}' is not numeric; values that are not numbers were treated as missing.")
        cols = requested
    else:
        cols = [
            str(c) for c in df.columns if ptypes.is_numeric_dtype(df[c]) and not ptypes.is_bool_dtype(df[c])
        ]
        if not cols:
            raise NodeError(
                "There are no numeric variables to describe.",
                why="Every column contains text or categories.",
                fix="Check that numbers use the right decimal mark in Read CSV.",
                code="no_numeric_columns",
            )
    rows = [describe_series(c, df[c]) for c in cols]
    for r in rows:
        if r["n"] and r["n"] < 3:
            ctx.warn(f"'{r['variable']}' has fewer than 3 values; shape statistics are not available.")
    columns = list(COLUMNS)
    if params.get("show_ci"):
        level = float(params.get("confidence") or 0.95)
        for r in rows:
            r["ci_lower"], r["ci_upper"] = mean_ci(r, level)
        columns += ["ci_lower", "ci_upper"]
        ctx.extra["confidence"] = level
    summary = pd.DataFrame(rows, columns=columns)
    decimals = params.get("decimals") or "auto"
    if decimals != "auto":
        numeric = [c for c in columns if c not in ("variable", "n", "missing")]
        summary[numeric] = summary[numeric].astype(float).round(int(decimals))
    text = ctx.interpret(rows=rows)
    ctx.extra["interpretation"] = text
    return {"table": summary, "text": text}


def mean_ci(row: dict[str, Any], level: float) -> tuple[float | None, float | None]:
    n, mean, se = row["n"], row.get("mean"), row.get("se")
    if n < 2 or mean is None or se is None:
        return None, None
    half = float(stats.t.ppf((1 + level) / 2, n - 1)) * se
    return mean - half, mean + half
