"""viz.histogram — bins computed deterministically in Python, rendered as a Vega-Lite spec.

Version 2 adds binning rules, groups, y scales, overlays and styling. With the default settings (rule
"auto") the intervals, counts and sentence are exactly those of version 1.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import get_meta
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import level_order
from statflow_core.stats.palette import apply_theme

RULE_NAMES = {
    "auto": "automatic (larger of Sturges and Freedman–Diaconis)",
    "fd": "Freedman–Diaconis",
    "sturges": "Sturges",
    "scott": "Scott",
    "count": "fixed number of bars",
    "width": "fixed bar width",
}
Y_TITLES = {"count": "Number of observations", "percent": "Percentage", "density": "Density"}
CURVE_POINTS = 120
CURVE_COLOURS = {"Kernel density": "#d55e00", "Normal": "#000000"}
MAX_BARS = 1000


def _pick_column(df: pd.DataFrame, column: str, ctx: NodeContext) -> str:
    if column:
        if column not in df.columns:
            raise NodeError(
                f"Variable not found: {column}",
                why="The incoming data has no column with that name.",
                fix="Pick the variable again in the inspector.",
                code="unknown_column",
            )
        return column
    numeric = _numeric_columns(df)
    if not numeric:
        raise NodeError(
            "There is no numeric variable to plot.",
            why="Every column contains text or categories.",
            fix="Use a numeric variable, or check the decimal mark in Read CSV.",
            code="no_numeric_columns",
        )
    ctx.warn(f"No variable chosen; showing '{numeric[0]}'. Pick another in the inspector.")
    return numeric[0]


def _numeric_columns(df: pd.DataFrame) -> list[str]:
    return [str(c) for c in df.columns if ptypes.is_numeric_dtype(df[c]) and not ptypes.is_bool_dtype(df[c])]


def bin_edges(values: np.ndarray, params: dict[str, Any]) -> np.ndarray:
    rule = params.get("bins_rule") or "auto"
    if rule == "count":
        return np.histogram_bin_edges(values, bins=int(params["bins"]))
    if rule == "width":
        width = float(params["bin_width"])
        lo, hi = float(values.min()), float(values.max())
        n = max(1, int(np.ceil((hi - lo) / width)) or 1)
        if n > MAX_BARS:
            raise NodeError(
                f"A bar width of {width:g} would make {n} bars.",
                why=f"The values go from {lo:g} to {hi:g}.",
                fix="Choose a wider bar, or the automatic rule.",
                code="too_many_bins",
            )
        edges = lo + width * np.arange(n + 1)
        if edges[-1] < hi:  # floating-point safety: the last edge must include the maximum
            edges = np.append(edges, edges[-1] + width)
        return edges
    return np.histogram_bin_edges(values, bins=rule)


def _scale(counts: np.ndarray, edges: np.ndarray, total: int, y_scale: str) -> np.ndarray:
    if y_scale == "percent":
        return counts / total * 100.0
    if y_scale == "density":
        return counts / (total * np.diff(edges))
    return counts.astype(float)


def _curve_scale(total: int, width: float, y_scale: str) -> float:
    """Factor that turns a probability density into the bars' y unit (equal-width bins)."""
    if y_scale == "count":
        return total * width
    if y_scale == "percent":
        return 100.0 * width
    return 1.0


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df: pd.DataFrame = inputs["table"]
    column = _pick_column(df, params.get("column") or "", ctx)
    group = params.get("group") or ""
    if group and group not in df.columns:
        raise NodeError(
            f"Group variable not found: {group}",
            why="The incoming data has no column with that name.",
            fix="Pick the group variable again, or clear it.",
            code="unknown_column",
        )
    x = pd.to_numeric(df[column], errors="coerce")
    missing = int(x.isna().sum())
    keep = x.notna()
    values = x[keep].to_numpy(dtype=float)
    if values.size == 0:
        raise NodeError(
            f"'{column}' has no numeric values.",
            why="All values are missing or text.",
            fix="Choose a numeric variable.",
            code="no_values",
        )

    edges = bin_edges(values, params)
    counts, edges = np.histogram(values, bins=edges)
    table = pd.DataFrame({"bin_start": edges[:-1], "bin_end": edges[1:], "count": counts.astype(int)})
    peak = int(np.argmax(counts))
    if group and df.loc[keep, group].isna().any():
        n_na = int(df.loc[keep, group].isna().sum())
        ctx.warn(f"{n_na} row(s) with a missing '{group}' are left out of the groups.")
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
    return render(inputs, params, ctx, {"bins": table})


def render(
    inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext, computed: dict[str, Any]
) -> dict[str, Any]:
    """Draw the chart from the computed intervals. Look-only settings (affects_cache: false) end here, so
    changing them re-renders a cached result without recomputing it (ADR 0023)."""
    df: pd.DataFrame = inputs["table"]
    table: pd.DataFrame = computed["bins"]
    column = params.get("column") or _numeric_columns(df)[0]
    group = params.get("group") or ""
    x = pd.to_numeric(df[column], errors="coerce")
    missing = int(x.isna().sum())
    keep = x.notna()
    values = x[keep].to_numpy(dtype=float)
    edges = np.append(table["bin_start"].to_numpy(float), float(table["bin_end"].iloc[-1]))
    counts = table["count"].to_numpy()
    y_scale = params.get("y_scale") or "count"
    width = float(edges[1] - edges[0])
    equal_width = bool(np.allclose(np.diff(edges), width))
    few_bins = counts.size <= 12

    labels = get_meta(df)["labels"]
    var_title = labels.get(column) or column
    x_title = params.get("x_label") or column
    y_title = params.get("y_label") or Y_TITLES[y_scale]
    title = params.get("title") or f"Distribution of {column}"

    # bars: one series per group (same edges), y in the chosen unit
    groups: list[tuple[str, np.ndarray]] = [("", values)]
    names: list[str] = []
    if group:
        g = df.loc[keep, group]
        groups = [(str(lv), values[(g == lv).to_numpy()]) for lv in level_order(g.dropna())]
        names = [name for name, _ in groups]
    rows: list[dict[str, Any]] = []
    curves: list[dict[str, Any]] = []
    rules: list[dict[str, Any]] = []
    for name, vals in groups:
        if vals.size == 0:
            continue
        c, _ = np.histogram(vals, bins=edges)
        y = _scale(c, edges, int(vals.size), y_scale)
        for i in range(c.size):
            row = {"bin_start": float(edges[i]), "bin_end": float(edges[i + 1]), "count": int(c[i])}
            if y_scale != "count":
                row[y_scale] = float(y[i])
            if group:
                row[group] = name
            rows.append(row)
        curves.extend(_curves(vals, edges, width, equal_width, y_scale, params, group, name))
        for key, fn in (("mean_line", np.mean), ("median_line", np.median)):
            if params.get(key):
                rule = {"stat": "Mean" if key == "mean_line" else "Median", "value": float(fn(vals))}
                if group:
                    rule[group] = name
                rules.append(rule)

    y_field = y_scale if y_scale != "count" else "count"
    y_format = ".1f" if y_scale == "percent" else (".4f" if y_scale == "density" else "d")
    axis = {} if params.get("show_grid", True) else {"grid": False}
    bars: dict[str, Any] = {
        "data": {"values": rows},
        "mark": {
            "type": "bar",
            "color": params.get("fill_color") or "#0072b2",
            "stroke": params.get("border_color") or "#ffffff",
            "strokeWidth": 0.5,
            **({"opacity": float(params["opacity"])} if params.get("opacity", 0.85) != 0.85 else {}),
        },
        "encoding": {
            "x": {
                "field": "bin_start",
                "type": "quantitative",
                # a tick per interval only when there are few; otherwise round ticks stay readable
                "bin": {"binned": True, "step": width} if equal_width and few_bins else {"binned": True},
                "title": x_title,
                **({"axis": axis} if axis else {}),
            },
            "x2": {"field": "bin_end"},
            "y": {
                "field": y_field,
                "type": "quantitative",
                "title": y_title,
                **({"axis": axis} if axis else {}),
            },
            "tooltip": [
                {"field": "bin_start", "title": "From", "format": ".2f"},
                {"field": "bin_end", "title": "To", "format": ".2f"},
                {"field": "count", "title": "Count"},
                *([{"field": y_field, "title": y_title, "format": y_format}] if y_scale != "count" else []),
            ],
        },
    }
    layers = [bars]
    kinds = ["bar"]
    if curves:
        present = [c for c in CURVE_COLOURS if any(r["curve"] == c for r in curves)]
        kinds.append("curve")
        layers.append(
            {
                "data": {"values": curves},
                "mark": {"type": "line", "strokeWidth": 2},
                "encoding": {
                    "x": {"field": "x", "type": "quantitative"},
                    "y": {"field": "y", "type": "quantitative"},
                    "color": {
                        "field": "curve",
                        "type": "nominal",
                        "title": None,
                        "scale": {"domain": present, "range": [CURVE_COLOURS[c] for c in present]},
                        "legend": {"orient": "bottom"},
                    },
                    "detail": {"field": group} if group else {"value": 1},
                },
            }
        )
    if rules:
        kinds.append("rule")
        layers.append(
            {
                "data": {"values": rules},
                "mark": {"type": "rule", "strokeDash": [4, 3], "strokeWidth": 1.5},
                "encoding": {
                    "x": {"field": "value", "type": "quantitative"},
                    "color": {"value": "#444444"},
                    "tooltip": [{"field": "stat"}, {"field": "value", "format": ".2f"}],
                },
            }
        )

    note = f"n = {values.size}" + (f"; {missing} missing value(s) not shown" if missing else "")
    note += f"; intervals: {RULE_NAMES[params.get('bins_rule') or 'auto']}."
    caption = params.get("caption") or ""
    title_spec: dict[str, Any] = {"text": title, "anchor": "start"}
    if caption:
        title_spec["subtitle"] = caption
    spec: dict[str, Any] = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "description": f"Histogram of {column}",
        "title": title_spec,
        "width": "container",
        "height": 260,
        "usermeta": {"statflow": {"n": int(values.size), "caption": f"{note} {caption}".strip()}},
    }
    if group:
        # one panel per group, stacked with a shared x axis (easiest to compare; fits a narrow panel)
        del spec["width"], spec["height"]
        spec["facet"] = {
            "row": {"field": group, "type": "nominal", "title": labels.get(group) or group, "sort": names}
        }
        bars["encoding"]["y"]["title"] = None  # one y title per panel does not fit; it goes in the subtitle
        subtitle = f"{y_title} by {labels.get(group) or group}"
        title_spec["subtitle"] = f"{subtitle} · {caption}" if caption else subtitle
        # a faceted chart needs one dataset: tag rows by layer and let each layer filter its own
        combined: list[dict[str, Any]] = []
        for kind, layer in zip(kinds, layers, strict=True):
            combined += [{**row, "_layer": kind} for row in layer.pop("data")["values"]]
            layer["transform"] = [{"filter": {"field": "_layer", "equal": kind}}]
        spec["data"] = {"values": combined}
        spec["spec"] = {"width": 240, "height": 100, "layer": layers}
    elif len(layers) == 1:
        spec.update(layers[0])
    else:
        spec["layer"] = layers
    if var_title != column:
        spec["usermeta"]["statflow"]["label"] = var_title
    return {"chart": apply_theme(spec, params.get("theme")), "bins": table}


def _curves(
    vals: np.ndarray,
    edges: np.ndarray,
    width: float,
    equal_width: bool,
    y_scale: str,
    params: dict[str, Any],
    group: str,
    name: str,
) -> list[dict[str, Any]]:
    want_kde, want_normal = bool(params.get("density_curve")), bool(params.get("normal_curve"))
    if not (want_kde or want_normal) or vals.size < 2 or float(np.std(vals)) == 0.0:
        return []
    if not equal_width and y_scale != "density":
        return []  # the curve cannot share the bars' unit when bars have different widths
    factor = _curve_scale(int(vals.size), width, y_scale)
    grid = np.linspace(float(edges[0]), float(edges[-1]), CURVE_POINTS)
    out: list[dict[str, Any]] = []
    if want_kde:
        from scipy.stats import gaussian_kde

        dens = gaussian_kde(vals)(grid)
        out += [
            {"curve": "Kernel density", "x": float(a), "y": float(b * factor)}
            for a, b in zip(grid, dens, strict=True)
        ]
    if want_normal:
        from scipy.stats import norm

        dens = norm.pdf(grid, loc=float(np.mean(vals)), scale=float(np.std(vals, ddof=1)))
        out += [
            {"curve": "Normal", "x": float(a), "y": float(b * factor)}
            for a, b in zip(grid, dens, strict=True)
        ]
    if group:
        for row in out:
            row[group] = name
    return out
