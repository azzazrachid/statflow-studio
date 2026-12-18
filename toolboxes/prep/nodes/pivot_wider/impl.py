"""prep.pivot_wider — long to wide with an aggregation (a pivot table)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import level_order, require


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    names = require(df, params["names_from"], "column for the new column names")
    values = require(df, params["values_from"], "value column")
    ids = list(params["id_columns"])
    for c in ids:
        require(df, c, "row identifier")
    if df[names].nunique() > 500:
        raise NodeError(
            f"'{names}' has {df[names].nunique()} different values — too many new columns.",
            why="Each value becomes a column.",
            fix="Choose a column with fewer values.",
            code="too_many_levels",
        )
    data = df.copy()
    if not ids:
        data["_all"] = "all"
        ids = ["_all"]
    agg = params["aggregate"]
    if agg != "count" and not pd.api.types.is_numeric_dtype(data[values]) and agg not in ("first",):
        raise NodeError(
            f"'{values}' is not numeric, so '{agg}' is not possible.",
            why="",
            fix="Use 'first' or 'count'.",
            code="not_numeric",
        )
    counts = data.groupby([*ids, names], observed=True).size()
    if agg == "first" and (counts > 1).any():
        ctx.warn("Some cells had several values; only the first was kept.")
    wide = data.pivot_table(index=ids, columns=names, values=values, aggfunc=agg, observed=True, sort=False)
    order = [lv for lv in level_order(data[names]) if lv in wide.columns]
    wide = wide[order]
    wide.columns = [str(c) for c in wide.columns]
    wide = wide.reset_index()
    if "_all" in wide.columns:
        wide = wide.drop(columns="_all")
    ctx.extra["interpretation"] = ctx.interpret(rows=len(wide), new_cols=len(order), names_from=names)
    return {"table": wide}
