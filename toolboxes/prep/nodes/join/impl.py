"""prep.join — merge two tables on key columns, with warnings about duplicates and unmatched rows."""

from __future__ import annotations

from typing import Any

from statflow_core.data.meta import get_meta, set_meta
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    left, right = inputs["left"], inputs["right"]
    on = list(params["on"]) or [c for c in left.columns if c in right.columns]
    right_on = list(params["right_on"]) or on
    if not on:
        raise NodeError(
            "The tables have no column in common.",
            why="Rows can only be matched on a shared key.",
            fix="Choose the matching column of each table.",
            code="missing_parameter",
        )
    if len(on) != len(right_on):
        raise NodeError(
            "Choose the same number of matching columns in both tables.",
            why=f"{len(on)} vs {len(right_on)}.",
            fix="Pick pairs of key columns.",
            code="invalid_parameter",
        )
    for c in on:
        if c not in left.columns:
            raise NodeError(
                f"'{c}' is not in the main table.", why="", fix="Pick the key again.", code="unknown_column"
            )
    for c in right_on:
        if c not in right.columns:
            raise NodeError(
                f"'{c}' is not in the table to add.", why="", fix="Pick the key again.", code="unknown_column"
            )
    l2, r2 = left.copy(), right.copy()
    for a, b in zip(on, right_on, strict=True):  # match '7' with 7
        if l2[a].dtype != r2[b].dtype:
            l2[a], r2[b] = l2[a].astype("string"), r2[b].astype("string")
    dup = int(r2.duplicated(right_on).sum())
    if dup:
        ctx.warn(f"{dup} key value(s) appear more than once in the table to add, so some rows were repeated.")
    out = l2.merge(r2, left_on=on, right_on=right_on, how=params["how"], suffixes=("", "_2"), indicator=True)
    matched = int((out["_merge"] == "both").sum())
    unmatched = int((out["_merge"] == "left_only").sum())
    if unmatched and params["how"] in ("left", "outer"):
        ctx.warn(f"{unmatched} row(s) of the main table found no match; their new columns are empty.")
    out = out.drop(columns="_merge")
    if right_on != on:
        out = out.drop(columns=[c for c in right_on if c not in on and c in out.columns])
    lm, rm = get_meta(left), get_meta(right)
    out.attrs = {}
    set_meta(
        out,
        labels={**rm["labels"], **lm["labels"]},
        value_labels={**rm["value_labels"], **lm["value_labels"]},
        measure={**rm["measure"], **lm["measure"]},
    )
    ctx.extra["interpretation"] = ctx.interpret(
        rows=len(out), matched=min(matched, len(left)), left_rows=len(left)
    )
    return {"table": out}
