"""viz.bar_chart — counts / % / mean (t-based 95% CI) / median / sum by category, optional split."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd
from scipy import stats

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import level_order, numeric, require
from statflow_core.stats.palette import OKABE_ITO, SCHEMA, apply_theme

TITLES = {
    "count": "Number of cases",
    "percent": "Percentage of cases",
    "mean": "Mean",
    "median": "Median",
    "sum": "Sum",
}


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    x = require(df, params["x"], "category variable")
    stat, group = params["statistic"], params["group"]
    keys = [x] + ([require(df, group, "split variable")] if group else [])
    data = df[keys].copy()
    if stat in ("mean", "median", "sum"):
        y = require(df, params["y"], "variable")
        data["_y"] = numeric(df, y)
    else:
        y = ""
    data = data.dropna(subset=keys)
    if data[x].nunique() > 40:
        raise NodeError(
            f"'{x}' has {data[x].nunique()} categories — too many bars.",
            why="",
            fix="Group categories with Recode, or use a Histogram for numbers.",
            code="too_many_levels",
        )
    rows = []
    for k, part in data.groupby(keys, observed=True, sort=False):
        k = k if isinstance(k, tuple) else (k,)
        rec: dict[str, Any] = {"x": str(k[0])}
        if group:
            rec["group"] = str(k[1])
        if stat in ("count", "percent"):
            rec["value"] = len(part)
        else:
            v = part["_y"].dropna()
            rec["n"] = len(v)
            rec["value"] = float(getattr(v, stat)()) if len(v) else None
            if stat == "mean" and len(v) > 1:
                half = float(stats.t.ppf(0.975, len(v) - 1)) * float(v.std(ddof=1)) / math.sqrt(len(v))
                rec["ci_low"], rec["ci_high"] = rec["value"] - half, rec["value"] + half
        rows.append(rec)
    if stat == "percent":
        if group:
            totals = {r["x"]: 0 for r in rows}
            for r in rows:
                totals[r["x"]] += r["value"]
            for r in rows:
                r["value"] = 100 * r["value"] / totals[r["x"]]
        else:
            total = sum(r["value"] for r in rows)
            for r in rows:
                r["value"] = 100 * r["value"] / total
    order = [str(v) for v in level_order(data[x])]
    horizontal = params["horizontal"]
    cat = {"field": "x", "type": "nominal", "title": x, "sort": order}
    val = {
        "field": "value",
        "type": "quantitative",
        "title": TITLES[stat]
        + (f" of {y}" if y else "")
        + (" (within each category)" if stat == "percent" and group else ""),
        "scale": {"zero": True},
    }
    enc: dict[str, Any] = {
        "x": val if horizontal else cat,
        "y": cat if horizontal else val,
        "tooltip": [{"field": "x", "title": x}, {"field": "value", "format": ".2f", "title": TITLES[stat]}],
    }
    if group:
        g_order = [str(v) for v in level_order(data[group])]
        enc["color"] = {
            "field": "group",
            "type": "nominal",
            "title": group,
            "sort": g_order,
            "scale": {"range": OKABE_ITO},
        }
        enc["yOffset" if horizontal else "xOffset"] = {"field": "group", "sort": g_order}
        enc["tooltip"].insert(1, {"field": "group", "title": group})
    layers: list[dict[str, Any]] = [
        {"mark": {"type": "bar", **({} if group else {"color": OKABE_ITO[0]})}, "encoding": enc}
    ]
    if stat == "mean" and params["error_bars"] and any("ci_low" in r for r in rows):
        eb: dict[str, Any] = {k: v for k, v in enc.items() if k not in ("color", "tooltip")}
        lo = {"field": "ci_low", "type": "quantitative"}
        eb["x" if horizontal else "y"] = lo
        eb["x2" if horizontal else "y2"] = {"field": "ci_high"}
        layers.append({"mark": {"type": "rule", "color": "#333", "strokeWidth": 1.5}, "encoding": eb})
    spec = {
        "$schema": SCHEMA,
        "description": f"Bar chart of {TITLES[stat].lower()} by {x}",
        "title": {"text": f"{TITLES[stat]}{' of ' + y if y else ''} by {x}", "anchor": "start"},
        "width": "container",
        "height": 260,
        "data": {"values": rows},
        "layer": layers,
        # cases behind the chart, for captions and the dashboard's "missing n" check (ADR 0020)
        "usermeta": {"statflow": {"n": int(data["_y"].notna().sum()) if y else len(data)}},
    }
    valid = [r for r in rows if r.get("value") is not None]
    top, bottom = max(valid, key=lambda r: r["value"]), min(valid, key=lambda r: r["value"])
    label = lambda r: r["x"] + (f" / {r['group']}" if group else "")  # noqa: E731
    ctx.extra["interpretation"] = ctx.interpret(
        top=label(top), top_value=top["value"], bottom=label(bottom), bottom_value=bottom["value"]
    )
    return {"chart": apply_theme(spec, params.get("theme")), "table": pd.DataFrame(rows)}
