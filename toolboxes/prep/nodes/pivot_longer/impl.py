"""prep.pivot_longer — wide to long (melt), keeping the order of the stacked columns."""

from __future__ import annotations

from typing import Any

import pandas as pd

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    cols = list(params["columns"])
    if len(cols) < 2:
        raise NodeError(
            "Choose at least two columns to stack.",
            why="Stacking one column changes nothing.",
            fix="Pick the columns that hold the same kind of measurement.",
            code="missing_parameter",
        )
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise NodeError(
            f"Column(s) not found: {', '.join(missing)}",
            why="",
            fix="Pick them again.",
            code="unknown_column",
        )
    names_to, values_to = params["names_to"].strip() or "variable", params["values_to"].strip() or "value"
    ids = [c for c in df.columns if c not in cols]
    if names_to in ids or values_to in ids:
        raise NodeError(
            "A new column name is already used.",
            why=f"'{names_to}' or '{values_to}' exists.",
            fix="Choose other names.",
            code="duplicate_columns",
        )
    long = df.reset_index(names="_row").melt(
        id_vars=["_row", *ids], value_vars=cols, var_name=names_to, value_name=values_to
    )
    long[names_to] = pd.Categorical(long[names_to], categories=cols)
    long = long.sort_values(["_row", names_to], kind="stable").drop(columns="_row").reset_index(drop=True)
    long[names_to] = long[names_to].astype(str)
    long[names_to] = pd.Categorical(long[names_to], categories=cols)
    if params["drop_missing"]:
        long = long.dropna(subset=[values_to]).reset_index(drop=True)
    carry(df, long)
    ctx.extra["interpretation"] = ctx.interpret(rows=len(long), n=len(cols))
    return {"table": long}
