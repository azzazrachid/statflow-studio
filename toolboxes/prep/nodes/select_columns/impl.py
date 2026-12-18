"""prep.select_columns — keep/drop/reorder/rename columns, keeping metadata."""

from __future__ import annotations

from typing import Any

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError


def parse_pairs(text: str, what: str) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for line in text.replace(";", "\n").splitlines():
        if not line.strip():
            continue
        if "=" not in line:
            raise NodeError(
                f"Cannot read '{line.strip()}'.",
                why=f"Each line must look like: {what}.",
                fix=f"Write one per line: {what}.",
                code="invalid_parameter",
            )
        old, new = (p.strip().strip('"').strip("'") for p in line.split("=", 1))
        pairs[old] = new
    return pairs


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    keep, drop = list(params["keep"]), set(params["drop"])
    rename = parse_pairs(params["rename"], "old name = new name")
    unknown = [c for c in [*keep, *drop, *rename] if c not in df.columns]
    if unknown:
        raise NodeError(
            f"Column(s) not found: {', '.join(unknown)}",
            why="They are not in the incoming data.",
            fix="Pick the columns again.",
            code="unknown_column",
        )
    cols = [c for c in (keep or list(df.columns)) if c not in drop]
    if not cols:
        raise NodeError(
            "No column is left.",
            why="Every column was removed.",
            fix="Keep at least one column.",
            code="no_columns",
        )
    out = df[cols].rename(columns=rename)
    if out.columns.duplicated().any():
        raise NodeError(
            "Two columns would have the same name.",
            why="Column names must be unique.",
            fix="Choose different new names.",
            code="duplicate_columns",
        )
    out = carry(df, out.copy(), rename)
    ctx.extra["interpretation"] = ctx.interpret(cols=len(cols), renamed=len(rename))
    return {"table": out}
