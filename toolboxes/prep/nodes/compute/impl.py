"""prep.compute — add a column from a safe expression."""

from __future__ import annotations

from typing import Any

from statflow_core.data.expressions import evaluate_series
from statflow_core.data.meta import carry, set_meta
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    name = params["name"].strip()
    if not name:
        raise NodeError(
            "Give the new variable a name.",
            why="Every column needs a name.",
            fix="Type a name, e.g. total_score.",
            code="missing_parameter",
        )
    values = evaluate_series(df, params["formula"])
    out = carry(df, df.copy())
    if name in df.columns:
        ctx.warn(f"The existing column '{name}' was replaced.")
    out[name] = values
    if params["label"]:
        set_meta(out, labels={name: params["label"]})
    missing = int(values.isna().sum())
    ctx.extra["interpretation"] = ctx.interpret(name=name, missing=missing)
    return {"table": out}
