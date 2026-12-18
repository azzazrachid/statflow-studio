"""prep.remove_duplicates — drop repeated rows (whole rows or chosen key columns)."""

from __future__ import annotations

from typing import Any

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    cols = list(params["columns"]) or None
    if cols and any(c not in df.columns for c in cols):
        raise NodeError(
            "A chosen column is not in the data.",
            why="",
            fix="Pick the columns again.",
            code="unknown_column",
        )
    out = carry(df, df.drop_duplicates(subset=cols, keep=params["keep"]).reset_index(drop=True))
    ctx.extra["interpretation"] = ctx.interpret(removed=len(df) - len(out), rows=len(out))
    return {"table": out}
