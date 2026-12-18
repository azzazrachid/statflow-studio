"""prep.filter — keep (or remove) rows matching a safe expression."""

from __future__ import annotations

from typing import Any

from statflow_core.data.expressions import evaluate_mask
from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    mask = evaluate_mask(df, params["condition"])
    if params["invert"]:
        mask = ~mask
    out = carry(df, df.loc[mask].reset_index(drop=True))
    if len(out) == 0:
        ctx.warn("No row meets the condition; the result is empty.")
    ctx.extra["interpretation"] = ctx.interpret(kept=len(out), total=len(df), removed=len(df) - len(out))
    return {"table": out}
