"""prep.convert_types — number / text / nominal / ordinal / date / boolean, setting the measurement level."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import carry, set_meta
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import level_order

TRUE = {"1", "yes", "y", "true", "oui", "vrai", "نعم", "t"}
FALSE = {"0", "no", "n", "false", "non", "faux", "لا", "f"}
MEASURE = {
    "number": "scale",
    "category": "nominal",
    "ordered": "ordinal",
    "boolean": "nominal",
    "date": "scale",
}


def to_number(s: pd.Series, decimal_comma: bool) -> pd.Series:
    if ptypes.is_numeric_dtype(s) and not ptypes.is_bool_dtype(s):
        return s
    text = (
        s.astype("string")
        .str.strip()
        .str.replace("\u00a0", "", regex=False)
        .str.replace(" ", "", regex=False)
    )
    if decimal_comma:
        text = text.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    text = text.str.replace("%", "", regex=False)
    return pd.to_numeric(text, errors="coerce")


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    cols = list(params["columns"])
    if not cols:
        raise NodeError(
            "Choose the variables to convert.",
            why="",
            fix="Pick one or more variables.",
            code="missing_parameter",
        )
    unknown = [c for c in cols if c not in df.columns]
    if unknown:
        raise NodeError(
            f"Column(s) not found: {', '.join(unknown)}",
            why="",
            fix="Pick them again.",
            code="unknown_column",
        )
    to = params["to"]
    out = carry(df, df.copy())
    failed = 0
    for c in cols:
        s = df[c]
        had = s.notna()
        if to == "number":
            new: pd.Series = to_number(s, params["decimal_comma"])
        elif to == "text":
            new = s.astype("string")
        elif to == "category":
            new = pd.Series(pd.Categorical(s, categories=level_order(s)), index=s.index)
        elif to == "ordered":
            order = [o.strip() for o in params["order"].split(",") if o.strip()]
            values = [str(v) for v in level_order(s)]
            text = s.map(
                lambda v: (
                    v if pd.isna(v) else (str(int(v)) if isinstance(v, float) and v.is_integer() else str(v))
                )
            )
            if order:
                missing_lv = [v for v in pd.unique(text.dropna()) if v not in order]
                if missing_lv:
                    raise NodeError(
                        f"Some values of '{c}' are not in the order: {', '.join(map(str, missing_lv[:5]))}.",
                        why="Every value needs a place in the order.",
                        fix="Add them to the order.",
                        code="invalid_parameter",
                    )
            else:
                order = [v if not v.endswith(".0") else v[:-2] for v in values]
            new = pd.Series(pd.Categorical(text, categories=order, ordered=True), index=s.index)
        elif to == "date":
            new = pd.to_datetime(s, errors="coerce", dayfirst=True, format="mixed")
        else:
            low = s.astype("string").str.strip().str.lower()
            new = pd.Series(
                np.where(low.isin(TRUE), True, np.where(low.isin(FALSE), False, None)),
                index=s.index,
                dtype="boolean",
            )
        lost = int((had & new.isna()).sum())
        if lost:
            failed += lost
            ctx.warn(f"{lost} value(s) of '{c}' could not be converted and became missing.")
        out[c] = new
    set_meta(out, measure={c: MEASURE[to] for c in cols if to in MEASURE})
    ctx.extra["interpretation"] = ctx.interpret(n=len(cols), to=to, failed=failed)
    return {"table": out}
