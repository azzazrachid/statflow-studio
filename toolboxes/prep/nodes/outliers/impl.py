"""prep.outliers — IQR (Tukey fences, type-7 quartiles) or z-score; flag / missing / remove / winsorize."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError


def limits(s: pd.Series, method: str, k: float) -> tuple[float, float]:
    x = s.dropna().astype(float)
    if method == "iqr":
        q1, q3 = np.quantile(x, [0.25, 0.75])
        return float(q1 - k * (q3 - q1)), float(q3 + k * (q3 - q1))
    m, sd = float(x.mean()), float(x.std(ddof=1))
    return m - k * sd, m + k * sd


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    cols = list(params["columns"]) or [
        str(c) for c in df.columns if ptypes.is_numeric_dtype(df[c]) and not ptypes.is_bool_dtype(df[c])
    ]
    if not cols:
        raise NodeError(
            "There are no numeric variables.",
            why="Outliers are defined for numbers.",
            fix="Choose numeric variables.",
            code="no_numeric_columns",
        )
    out = carry(df, df.copy())
    any_out = pd.Series(False, index=df.index)
    n_out = 0
    for c in cols:
        if c not in df.columns or not ptypes.is_numeric_dtype(df[c]):
            raise NodeError(
                f"'{c}' is not a numeric column.", why="", fix="Choose numeric variables.", code="not_numeric"
            )
        lo, hi = limits(df[c], params["method"], params["k"])
        m = ((df[c] < lo) | (df[c] > hi)).fillna(False)
        n_out += int(m.sum())
        any_out |= m
        if params["action"] == "flag":
            out[f"{c}_outlier"] = m.astype(int)
        elif params["action"] == "missing":
            out[c] = df[c].where(~m, np.nan)
        elif params["action"] == "winsorize":
            out[c] = df[c].clip(lower=lo, upper=hi)
    if params["action"] == "remove":
        out = carry(df, out.loc[~any_out].reset_index(drop=True))
        if len(df) and any_out.mean() > 0.05:
            ctx.warn(
                f"{any_out.mean() * 100:.0f}% of rows were removed; report this and compare with the result "
                "without removal."
            )
    ctx.extra["interpretation"] = ctx.interpret(n_out=n_out, n_cols=len(cols), action=params["action"])
    return {"table": out}
