"""prep.clean_text — trim, collapse spaces, unify case, empty strings to missing."""

from __future__ import annotations

from typing import Any

from pandas.api import types as ptypes

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    cols = list(params["columns"]) or [
        str(c)
        for c in df.columns
        if not ptypes.is_numeric_dtype(df[c]) and not ptypes.is_datetime64_any_dtype(df[c])
    ]
    unknown = [c for c in cols if c not in df.columns]
    if unknown:
        raise NodeError(
            f"Column(s) not found: {', '.join(unknown)}",
            why="",
            fix="Pick them again.",
            code="unknown_column",
        )
    out = carry(df, df.copy())
    changed = 0
    for c in cols:
        orig = df[c]
        s = orig.astype("string")
        if params["trim"]:
            s = s.str.strip()
        if params["collapse"]:
            s = s.str.replace(r"\s+", " ", regex=True)
        if params["case"] != "keep":
            s = getattr(s.str, params["case"])()
        if params["empty_to_missing"]:
            s = s.mask(s == "")
        changed += int((s.fillna("\0") != orig.astype("string").fillna("\0")).sum())
        out[c] = s
    ctx.extra["interpretation"] = ctx.interpret(changed=changed, n=len(cols))
    return {"table": out}
