"""survey.scale_score — mean or (prorated) sum of the items answered, if enough items were answered."""

from __future__ import annotations

import math
import re
from typing import Any

import pandas as pd

from statflow_core.data.meta import carry, set_meta
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import numeric, require


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    items = list(params["items"] or [])
    if len(items) < 2:
        raise NodeError(
            "Choose at least two items.",
            why="A scale score combines several items.",
            fix="Pick the items in the inspector.",
            code="too_few_items",
        )
    for c in items:
        require(df, c, "items")
    name = str(params["name"]).strip()
    if not re.fullmatch(r"[^\W\d]\w*", name):
        raise NodeError(
            f"'{name}' is not a valid variable name.",
            why="Use letters, digits and _ ; start with a letter.",
            fix="E.g. satisfaction or score_1.",
            code="invalid_name",
        )
    X = pd.DataFrame({c: numeric(df, c, "item") for c in items})
    k = len(items)
    answered = X.notna().sum(axis=1)
    need = math.ceil(float(params["min_answered"]) * k - 1e-9)
    mean = X.mean(axis=1, skipna=True)
    score = mean if params["method"] == "mean" else mean * k
    score = score.where(answered >= need)
    out = carry(df, df.copy())
    out[name] = score
    method_name = "average" if params["method"] == "mean" else "total"
    set_meta(
        out,
        labels={name: params.get("label") or f"{method_name.capitalize()} of {', '.join(items)}"},
        measure={name: "scale"},
    )
    missing = int(score.isna().sum())
    ctx.extra["interpretation"] = ctx.interpret(
        name=name,
        method_name=method_name,
        k=k,
        mean=float(score.mean()),
        sd=float(score.std()),
        missing=missing,
        items=items,
        method=params["method"],
    )
    return {"table": out}
