"""prep.sort — stable sort by one or more columns (missing values last)."""

from __future__ import annotations

from typing import Any

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    by = list(params["by"])
    if not by:
        raise NodeError(
            "Choose the variable(s) to sort by.",
            why="",
            fix="Pick one or more variables.",
            code="missing_parameter",
        )
    if any(c not in df.columns for c in by):
        raise NodeError(
            "A chosen column is not in the data.", why="", fix="Pick it again.", code="unknown_column"
        )
    out = df.sort_values(by, ascending=not params["descending"], kind="stable", na_position="last")
    ctx.extra["interpretation"] = ctx.interpret(by=", ".join(by))
    return {"table": carry(df, out.reset_index(drop=True))}
