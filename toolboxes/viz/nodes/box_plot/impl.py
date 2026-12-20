"""viz.box_plot — Tukey box plots computed in Python (type-7 quartiles, 1.5 × IQR whiskers)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from statflow_core.nodes.types import NodeContext
from statflow_core.stats.columns import complete, level_order, numeric, require
from statflow_core.stats.palette import OKABE_ITO, SCHEMA, apply_theme


def box_stats(name: str, x: np.ndarray) -> dict[str, Any]:
    q1, med, q3 = np.quantile(x, [0.25, 0.5, 0.75])
    iqr = q3 - q1
    lo_f, hi_f = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    inside = x[(x >= lo_f) & (x <= hi_f)]
    out = x[(x < lo_f) | (x > hi_f)]
    return {
        "group": name,
        "n": len(x),
        "min": float(x.min()),
        "whisker_low": float(inside.min()),
        "q1": float(q1),
        "median": float(med),
        "q3": float(q3),
        "whisker_high": float(inside.max()),
        "max": float(x.max()),
        "mean": float(x.mean()),
        "n_out": len(out),
        "_out": [float(v) for v in out],
    }


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    col = require(df, params["column"], "variable")
    group = params["group"]
    if group:
        require(df, group, "grouping variable")
        data = pd.DataFrame({"y": numeric(df, col), "g": df[group]})
        data = complete(data, ["y", "g"], ctx, [col, group])
        levels = level_order(data["g"])
        if len(levels) > 30:
            ctx.warn(f"'{group}' has {len(levels)} groups; only the first 30 are shown.")
            levels = levels[:30]
        groups = {str(lv): data.loc[data["g"] == lv, "y"].to_numpy(float) for lv in levels}
    else:
        groups = {col: numeric(df, col).dropna().to_numpy(float)}
    stats_rows = [box_stats(g, x) for g, x in groups.items() if len(x)]
    boxes = [{k: v for k, v in r.items() if k != "_out"} for r in stats_rows]
    outliers = [{"group": r["group"], "value": v} for r in stats_rows for v in r["_out"]]
    order = [r["group"] for r in stats_rows]
    x_enc = {
        "field": "group",
        "type": "nominal",
        "title": group or None,
        "sort": order,
        "axis": {"labelAngle": 0} if len(order) < 6 else {},
    }
    color = (
        {"field": "group", "type": "nominal", "sort": order, "legend": None, "scale": {"range": OKABE_ITO}}
        if group
        else {"value": OKABE_ITO[0]}
    )
    layers: list[dict[str, Any]] = [
        {
            "data": {"values": boxes},
            "mark": {"type": "rule"},
            "encoding": {
                "x": x_enc,
                "y": {"field": "whisker_low", "type": "quantitative", "title": col, "scale": {"zero": False}},
                "y2": {"field": "whisker_high"},
            },
        },
        {
            "data": {"values": boxes},
            "mark": {"type": "bar", "size": 36, "opacity": 0.85},
            "encoding": {
                "x": x_enc,
                "y": {"field": "q1", "type": "quantitative"},
                "y2": {"field": "q3"},
                "color": color,
                "tooltip": [
                    {"field": "group", "title": "Group"},
                    {"field": "n"},
                    {"field": "median", "format": ".2f", "title": "Median"},
                    {"field": "q1", "format": ".2f", "title": "Q1"},
                    {"field": "q3", "format": ".2f", "title": "Q3"},
                    {"field": "mean", "format": ".2f", "title": "Mean"},
                ],
            },
        },
        {
            "data": {"values": boxes},
            "mark": {"type": "tick", "color": "white", "size": 36, "thickness": 2},
            "encoding": {"x": x_enc, "y": {"field": "median", "type": "quantitative"}},
        },
    ]
    if outliers:
        layers.append(
            {
                "data": {"values": outliers},
                "mark": {"type": "point", "filled": True, "color": "#D55E00"},
                "encoding": {
                    "x": x_enc,
                    "y": {"field": "value", "type": "quantitative"},
                    "tooltip": [{"field": "group"}, {"field": "value", "format": ".2f"}],
                },
            }
        )
    if params["points"]:
        pts = [{"group": g, "value": float(v)} for g, x in groups.items() for v in x[:5000]]
        layers.append(
            {
                "data": {"values": pts},
                "mark": {"type": "point", "opacity": 0.35, "size": 12, "color": "#555"},
                "encoding": {
                    "x": x_enc,
                    "xOffset": {"field": "jitter", "type": "quantitative"},
                    "y": {"field": "value", "type": "quantitative"},
                },
                "transform": [{"calculate": "random()", "as": "jitter"}],
            }
        )
    spec = {
        "$schema": SCHEMA,
        "description": f"Box plot of {col}" + (f" by {group}" if group else ""),
        "title": {"text": f"{col}" + (f" by {group}" if group else ""), "anchor": "start"},
        "width": "container",
        "height": 280,
        "layer": layers,
        "usermeta": {"statflow": {"n": int(sum(len(v) for v in groups.values()))}},
    }
    ctx.extra["interpretation"] = ctx.interpret(groups=boxes)
    return {"chart": apply_theme(spec, params.get("theme")), "table": pd.DataFrame(boxes)}
