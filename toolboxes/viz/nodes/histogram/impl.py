"""viz.histogram — bins computed deterministically in Python, rendered as a Vega-Lite spec."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.nodes.types import NodeContext, NodeError

ACCENT = "#0072B2"  # Okabe–Ito blue (colour-blind safe)


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df: pd.DataFrame = inputs["table"]
    column = params.get("column") or ""
    if not column:
        numeric = [
            str(c) for c in df.columns if ptypes.is_numeric_dtype(df[c]) and not ptypes.is_bool_dtype(df[c])
        ]
        if not numeric:
            raise NodeError(
                "There is no numeric variable to plot.",
                why="Every column contains text or categories.",
                fix="Use a numeric variable, or check the decimal mark in Read CSV.",
                code="no_numeric_columns",
            )
        column = numeric[0]
        ctx.warn(f"No variable chosen; showing '{column}'. Pick another in the inspector.")
    if column not in df.columns:
        raise NodeError(
            f"Variable not found: {column}",
            why="The incoming data has no column with that name.",
            fix="Pick the variable again in the inspector.",
            code="unknown_column",
        )
    x = pd.to_numeric(df[column], errors="coerce")
    missing = int(x.isna().sum())
    values = x.dropna().to_numpy(dtype=float)
    if values.size == 0:
        raise NodeError(
            f"'{column}' has no numeric values.",
            why="All values are missing or text.",
            fix="Choose a numeric variable.",
            code="no_values",
        )

    bins_arg: int | str = params["bins"] if params["bins"] else "auto"
    edges = np.histogram_bin_edges(values, bins=bins_arg)
    counts, edges = np.histogram(values, bins=edges)
    table = pd.DataFrame({"bin_start": edges[:-1], "bin_end": edges[1:], "count": counts.astype(int)})
    peak = int(np.argmax(counts))

    spec: dict[str, Any] = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "description": f"Histogram of {column}",
        "title": {"text": f"Distribution of {column}", "anchor": "start"},
        "width": "container",
        "height": 260,
        "data": {"values": table.to_dict(orient="records")},
        "mark": {"type": "bar", "color": ACCENT, "stroke": "white", "strokeWidth": 0.5},
        "encoding": {
            "x": {
                "field": "bin_start",
                "type": "quantitative",
                "bin": {"binned": True, "step": float(edges[1] - edges[0])},
                "title": column,
            },
            "x2": {"field": "bin_end"},
            "y": {"field": "count", "type": "quantitative", "title": "Number of observations"},
            "tooltip": [
                {"field": "bin_start", "title": "From", "format": ".2f"},
                {"field": "bin_end", "title": "To", "format": ".2f"},
                {"field": "count", "title": "Count"},
            ],
        },
        "usermeta": {"statflow": {"n": int(values.size)}},
    }
    if missing:
        ctx.warn(f"{missing} missing value(s) in '{column}' are not shown.")
    ctx.extra["interpretation"] = ctx.interpret(
        column=column,
        n=int(values.size),
        n_bins=int(counts.size),
        lo=float(edges[0]),
        hi=float(edges[-1]),
        peak_count=int(counts[peak]),
        peak_lo=float(edges[peak]),
        peak_hi=float(edges[peak + 1]),
        missing=missing,
    )
    return {"chart": spec, "bins": table}
