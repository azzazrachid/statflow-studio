"""viz.scatter_plot — points (sampled above 5 000) with a least-squares line computed in Python."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from statflow_core.nodes.types import NodeContext
from statflow_core.stats.columns import complete, level_order, numeric, require
from statflow_core.stats.palette import OKABE_ITO, SCHEMA, apply_theme

MAX_POINTS = 5000


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    x, y = require(df, params["x"], "x variable"), require(df, params["y"], "y variable")
    color = params["color"]
    data = pd.DataFrame({"x": numeric(df, x), "y": numeric(df, y)})
    if color:
        data["c"] = df[require(df, color, "colour variable")].astype("string")
    data = complete(data, list(data.columns), ctx, [x, y, *([color] if color else [])])
    shown = data
    if len(data) > MAX_POINTS:
        shown = data.sample(MAX_POINTS, random_state=2027)
        ctx.warn(
            f"{len(data)} points: a random sample of {MAX_POINTS} is drawn (the trend line uses all points)."
        )
    enc: dict[str, Any] = {
        "x": {"field": "x", "type": "quantitative", "title": x, "scale": {"zero": False}},
        "y": {"field": "y", "type": "quantitative", "title": y, "scale": {"zero": False}},
        "tooltip": [{"field": "x", "title": x}, {"field": "y", "title": y}],
    }
    if color:
        order = [str(v) for v in level_order(data["c"])]
        enc["color"] = {
            "field": "c",
            "type": "nominal",
            "title": color,
            "sort": order,
            "scale": {"range": OKABE_ITO},
        }
        enc["tooltip"].append({"field": "c", "title": color})
    layers: list[dict[str, Any]] = [
        {
            "data": {"values": shown.to_dict("records")},
            "mark": {
                "type": "point",
                "filled": True,
                "opacity": 0.65,
                **({} if color else {"color": OKABE_ITO[0]}),
            },
            "encoding": enc,
        }
    ]
    slope = r = None
    if params["trend"] and len(data) >= 3 and data["x"].nunique() > 1:
        b1, b0 = np.polyfit(data["x"], data["y"], 1)
        slope, r = float(b1), float(np.corrcoef(data["x"], data["y"])[0, 1])
        x0, x1 = float(data["x"].min()), float(data["x"].max())
        layers.append(
            {
                "data": {"values": [{"x": x0, "y": b0 + b1 * x0}, {"x": x1, "y": b0 + b1 * x1}]},
                "mark": {"type": "line", "color": "#D55E00", "strokeWidth": 2},
                "encoding": {
                    "x": {"field": "x", "type": "quantitative"},
                    "y": {"field": "y", "type": "quantitative"},
                },
            }
        )
    spec = {
        "$schema": SCHEMA,
        "description": f"Scatter plot of {y} against {x}",
        "title": {"text": f"{y} against {x}", "anchor": "start"},
        "width": "container",
        "height": 280,
        "layer": layers,
        "usermeta": {"statflow": {"n": len(data)}},
    }
    ctx.extra["interpretation"] = ctx.interpret(n=len(data), slope=slope, r=r, x=x, y=y)
    return {"chart": apply_theme(spec, params.get("theme"))}
