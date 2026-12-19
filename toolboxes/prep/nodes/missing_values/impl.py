"""prep.missing_values — user-missing codes, then keep / drop / fill (mean, median, mode, value) / flag."""

from __future__ import annotations

import contextlib
from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError


def _codes(text: str) -> list[Any]:
    out: list[Any] = []
    for part in text.split(","):
        p = part.strip()
        if not p:
            continue
        out.append(p)
        with contextlib.suppress(ValueError):
            out.append(float(p))
    return out


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    cols = list(params["columns"]) or [str(c) for c in df.columns]
    unknown = [c for c in cols if c not in df.columns]
    if unknown:
        raise NodeError(
            f"Column(s) not found: {', '.join(unknown)}",
            why="",
            fix="Pick them again.",
            code="unknown_column",
        )
    out = carry(df, df.copy())
    converted = 0
    codes = _codes(params["codes"])
    if codes:
        for c in cols:
            s = out[c]
            if ptypes.is_numeric_dtype(s):
                nums = [v for v in codes if isinstance(v, float)]
                m = s.isin(nums)
            else:
                m = (
                    s.astype("string")
                    .str.strip()
                    .isin([str(v) for v in codes if isinstance(v, str)])
                    .fillna(False)
                )
            converted += int(m.sum())
            if m.any():
                if isinstance(s.dtype, pd.CategoricalDtype):
                    out[c] = s.astype(object).where(~m, np.nan)
                else:
                    out[c] = s.where(~m, np.nan)
    strategy = params["strategy"]
    before = int(out[cols].isna().sum().sum())
    # numbers for the interpretation template (the sentence itself lives in node.yaml / i18n)
    counts = {"kept": before, "removed": 0, "total": len(out), "filled": 0}
    if strategy == "drop_rows":
        n0 = len(out)
        out = carry(df, out.dropna(subset=cols).reset_index(drop=True))
        counts["removed"] = n0 - len(out)
        if n0 and (n0 - len(out)) / n0 > 0.2:
            ctx.warn("More than 20% of rows were removed; the remaining data may not represent everyone.")
    elif strategy in ("mean", "median", "mode", "value"):
        filled = 0
        for c in cols:
            s = out[c]
            n = int(s.isna().sum())
            if not n:
                continue
            if strategy in ("mean", "median"):
                if not ptypes.is_numeric_dtype(s):
                    ctx.warn(f"'{c}' is not numeric; it was not filled with the {strategy}.")
                    continue
                fill: Any = s.mean() if strategy == "mean" else s.median()
            elif strategy == "mode":
                modes = s.mode(dropna=True)
                if modes.empty:
                    continue
                fill = modes.iloc[0]
            else:
                fill = params["value"]
                if ptypes.is_numeric_dtype(s):
                    try:
                        fill = float(fill)
                    except ValueError as exc:
                        raise NodeError(
                            f"'{fill}' is not a number, but '{c}' is numeric.",
                            why="",
                            fix="Enter a number.",
                            code="invalid_parameter",
                        ) from exc
            if isinstance(s.dtype, pd.CategoricalDtype) and fill not in s.cat.categories:
                s = s.cat.add_categories([fill])
            out[c] = s.fillna(fill)
            filled += n
        counts["filled"] = filled
        if strategy in ("mean", "median") and filled:
            ctx.warn("Filling with the mean or median shrinks the spread and can bias results; report it.")
    elif strategy == "flag":
        for c in cols:
            if out[c].isna().any():
                out[f"{c}_missing"] = out[c].isna().astype(int)
    ctx.extra["interpretation"] = ctx.interpret(converted=converted, strategy=strategy, **counts)
    return {"table": out}
