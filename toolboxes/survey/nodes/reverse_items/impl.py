"""survey.reverse_items — new = lowest + highest − answer, value labels reversed with the answers."""

from __future__ import annotations

from typing import Any

import pandas as pd

from statflow_core.data.meta import carry, get_meta, set_meta
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import numeric, require


def scale_bounds(
    df: pd.DataFrame, items: list[str], low: Any, high: Any, ctx: NodeContext
) -> tuple[float, float]:
    """The possible answer range: from the user, else the value labels, else the data (with a warning)."""
    if low is not None and high is not None:
        lo, hi = float(low), float(high)
    else:
        labelled: list[float] = []
        vl = get_meta(df)["value_labels"]
        for c in items:
            for k in vl.get(c, {}):
                try:
                    labelled.append(float(k))
                except (TypeError, ValueError):
                    continue
        if labelled:
            lo = float(low) if low is not None else min(labelled)
            hi = float(high) if high is not None else max(labelled)
        else:
            observed = pd.concat([numeric(df, c, "item") for c in items])
            lo = float(low) if low is not None else float(observed.min())
            hi = float(high) if high is not None else float(observed.max())
            ctx.warn(
                f"The scale range {lo:g}–{hi:g} was taken from the answers given. "
                "If the questionnaire allowed "
                "answers outside this range, enter the lowest and highest possible answers."
            )
    if not hi > lo:
        raise NodeError(
            "The highest possible answer must be larger than the lowest.",
            why=f"Got {lo:g} and {hi:g}.",
            fix="Enter the scale range, e.g. 1 and 5.",
            code="invalid_range",
        )
    return lo, hi


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    items = list(params["items"] or [])
    if not items:
        raise NodeError(
            "Choose the items to reverse.",
            why="No item selected.",
            fix="Pick them in the inspector.",
            code="missing_parameter",
        )
    for c in items:
        require(df, c, "items")
    lo, hi = scale_bounds(df, items, params.get("scale_min"), params.get("scale_max"), ctx)
    out = carry(df, df.copy())
    meta = get_meta(df)
    names: list[str] = []
    for c in items:
        x = numeric(df, c, "item")
        outside = int(((x < lo) | (x > hi)).sum())
        if outside:
            raise NodeError(
                f"'{c}' has {outside} answer(s) outside {lo:g}–{hi:g}.",
                why="Reversing only makes sense within the answer scale.",
                fix="Check the scale range, or clean the item first.",
                code="out_of_range",
            )
        new = c + params["suffix"] if params["mode"] == "new" else c
        reversed_ = lo + hi - x
        if (x.dropna() == x.dropna().round()).all():
            reversed_ = reversed_.round().astype("Int64")
        out[new] = reversed_
        names.append(new)
        labels = meta["value_labels"].get(c)
        set_meta(
            out,
            labels={new: f"{meta['labels'].get(c, c)} (reversed)"},
            value_labels={new: {_num(lo + hi - float(k)): v for k, v in labels.items()}} if labels else None,
            measure={new: meta["measure"].get(c, "")},
        )
    ctx.extra["interpretation"] = ctx.interpret(
        n=len(items), low=f"{lo:g}", high=f"{hi:g}", mode=params["mode"], names=", ".join(names), items=items
    )
    return {"table": out}


def _num(v: float) -> Any:
    return int(v) if float(v).is_integer() else v
