"""stats.survival — Kaplan–Meier curves by group, log-rank test, optional Cox model."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import require
from statflow_core.stats.palette import OKABE_ITO, SCHEMA
from statflow_core.stats.report import Check, Table
from statflow_core.stats.survival import Cox, Curve, cox, kaplan_meier, logrank


def _label(v: Any) -> str:
    """One text form for a value, whatever its type ('1' for 1 and 1.0, 'Yes' for Yes)."""
    if isinstance(v, (int, float, np.number)) and not isinstance(v, bool):
        f = float(v)
        return str(int(f)) if f.is_integer() else repr(f)
    return str(v)


def _sorted_levels(s: pd.Series) -> list[str]:
    """Values in a stable order: numeric when the column is numeric, alphabetical otherwise."""
    vals = s.dropna().unique().tolist()
    if pd.api.types.is_numeric_dtype(s):
        return [_label(v) for v in sorted(vals, key=float)]
    return sorted(_label(v) for v in vals)


def _curve_chart(curves: dict[str, Curve]) -> dict[str, Any]:
    rows = []
    for name, c in curves.items():
        rows.append({"time": 0.0, "survival": 1.0, "group": name})
        for t, s in zip(c.times, c.survival, strict=True):
            rows.append({"time": t, "survival": s, "group": name})
    return {
        "$schema": SCHEMA,
        "title": "Survival curves (Kaplan–Meier)",
        "width": "container",
        "height": 280,
        "data": {"values": rows},
        "mark": {"type": "line", "interpolate": "step-after", "strokeWidth": 2},
        "encoding": {
            "x": {"field": "time", "type": "quantitative", "title": "Time"},
            "y": {
                "field": "survival",
                "type": "quantitative",
                "title": "Share without the event",
                "scale": {"domain": [0, 1]},
            },
            "color": {
                "field": "group",
                "type": "nominal",
                "title": None,
                "scale": {"range": [OKABE_ITO[i % len(OKABE_ITO)] for i in range(len(curves))]},
            },
        },
    }


def _cox_design(d: pd.DataFrame, predictors: list[str], categorical: list[str]) -> pd.DataFrame:
    """Numeric predictors as they are; categorical ones as dummies (first level = reference, as in R)."""
    parts = []
    for c in predictors:
        s = d[c]
        if c in categorical or not pd.api.types.is_numeric_dtype(s):
            dummies = pd.get_dummies(s.astype(str), prefix=c, drop_first=True, dtype=float)
            parts.append(dummies)
        else:
            parts.append(s.astype(float).rename(c))
    return pd.concat(parts, axis=1)


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    duration, event = params["duration"], params["event"]
    group = params["group"] or ""
    predictors = list(params["predictors"] or [])
    require(df, duration, "time")
    require(df, event, "event")
    for c in [group, *predictors]:
        if c:
            require(df, c, "column")
    cols = list(dict.fromkeys([duration, event, *([group] if group else []), *predictors]))
    d = df[cols].dropna().reset_index(drop=True)
    if len(d) < len(df):
        ctx.warn(f"{len(df) - len(d)} row(s) with a missing value were left out.")
    t = pd.to_numeric(d[duration], errors="coerce")
    ok = t.notna() & (t >= 0)
    d, t = d[ok].reset_index(drop=True), t[ok].reset_index(drop=True)
    if len(d) < 5:
        raise NodeError(
            f"Only {len(d)} case(s) with a time and an event value.",
            why="Survival curves need several cases followed over time.",
            fix="Check the time and event columns.",
            code="too_few_values",
        )
    levels = _sorted_levels(d[event])
    if len(levels) < 2:
        raise NodeError(
            f"The event column {event} has only one value.",
            why="Without both a censored and an event value nothing can be estimated.",
            fix="Choose a column that says whether the event happened.",
            code="constant_event",
        )
    chosen = params["event_value"]
    if chosen not in ("", None):
        event_value = _label(chosen)
    else:
        binary = pd.api.types.is_numeric_dtype(d[event]) and {"0", "1"} <= set(levels)
        event_value = "1" if binary else levels[-1]
    e = (d[event].map(_label) == event_value).astype(int).to_numpy()
    times = t.to_numpy(float)
    n, events = len(d), int(e.sum())
    censored = n - events
    if events < 2:
        raise NodeError(
            f"Only {events} case(s) with the event '{event_value}'.",
            why="At least two events are needed to estimate survival.",
            fix=f"Check which value of {event} marks the event (chosen: {event_value}).",
            code="too_few_events",
        )
    labels = d[group].map(_label).to_numpy() if group else np.array(["All"] * n)
    group_names = sorted(set(labels)) if group else ["All"]
    if group and len(group_names) < 2:
        ctx.warn(f"{group} has only one value: no log-rank test.")
    confidence = float(params["confidence"])
    curves = {g: kaplan_meier(times[labels == g], e[labels == g], confidence) for g in group_names}
    lr = logrank(times, e, labels) if len(group_names) > 1 else None
    confidence_pct = 100 * confidence

    cox_fit: Cox | None = None
    if predictors:
        X = _cox_design(d, predictors, list(params["categorical"] or []))
        if X.shape[1] >= len(d) or events < 5:
            ctx.warn("Too few events for a Cox model with these predictors: it was not fitted.")
        else:
            cox_fit = cox(times, e, X)
    values: dict[str, Any] = {
        "n": n,
        "events": events,
        "censored": censored,
        "censored_pct": float(100 * censored / n),
    }
    medians: list[dict[str, Any]] = []
    for g, c in curves.items():
        values[f"n.{g}"] = int((labels == g).sum())
        values[f"events.{g}"] = int(e[labels == g].sum())
        if c.median is not None:
            values[f"median.{g}"] = c.median
            medians.append({"group": g, "median": c.median})
            if c.median_low is not None:
                values[f"median_low.{g}"] = c.median_low
            if c.median_high is not None:
                values[f"median_high.{g}"] = c.median_high
    if lr is not None:
        values["logrank_chi2"] = lr.chi2
        values["logrank_df"] = lr.df
        values["logrank_p"] = lr.p
    if cox_fit is not None:
        values["cox_chi2"] = cox_fit.chi2
        values["cox_p"] = cox_fit.chi2_p
        for term, b, se, p, r in zip(
            cox_fit.terms, cox_fit.coef, cox_fit.se, cox_fit.p, cox_fit.ph_r, strict=True
        ):
            values[f"hr.{term}"] = float(np.exp(b))
            values[f"hr_low.{term}"] = float(np.exp(b - 1.96 * se))
            values[f"hr_high.{term}"] = float(np.exp(b + 1.96 * se))
            values[f"cox_p.{term}"] = p
            values[f"ph_r.{term}"] = r
    cox_rows = (
        [
            {
                "term": term,
                "hr": float(np.exp(b)),
                "low": float(np.exp(b - 1.96 * se)),
                "high": float(np.exp(b + 1.96 * se)),
                "p": p,
            }
            for term, b, se, p in zip(cox_fit.terms, cox_fit.coef, cox_fit.se, cox_fit.p, strict=True)
        ]
        if cox_fit
        else []
    )

    # at-risk table at four times spread over the follow-up
    horizon = float(times.max())
    marks = [horizon * q for q in (0.25, 0.5, 0.75, 1.0)]
    risk_cols = [("group", "Group", "text")] + [(f"t{i}", f"{m:.1f}", "int") for i, m in enumerate(marks, 1)]
    risk_rows = [
        {"group": g, **{f"t{i}": curves[g].at_risk(m) for i, m in enumerate(marks, 1)}} for g in group_names
    ]
    min_events_group = min(int(e[labels == g].sum()) for g in group_names)
    checks = [
        Check(
            "enough_events",
            "Enough events",
            "green" if events >= 20 else "amber" if events >= 10 else "red",
            f"{events} event(s) and {censored} censored case(s).",
            "Few events make the curve's tail and the tests unstable." if events < 20 else "",
        ),
        Check(
            "events_per_group",
            "Events in each group",
            "green" if min_events_group >= 10 else "amber",
            f"Fewest events in one group: {min_events_group}.",
            "A group with few events has a very wide confidence band." if min_events_group < 10 else "",
        ),
        Check(
            "censoring",
            "Censoring",
            "green" if censored else "amber",
            f"{100 * censored / n:.0f} % of the cases were censored "
            "(followed until the end without the event)."
            if censored
            else "Nothing was censored: every case had the event (ordinary methods also work).",
        ),
    ]
    if cox_fit is not None:
        epv = events / max(len(cox_fit.terms), 1)
        worst = max(zip(cox_fit.ph_r, cox_fit.terms, strict=True), key=lambda x: abs(x[0]))
        checks += [
            Check(
                "events_per_variable",
                "Enough events per predictor",
                "green" if epv >= 10 else "amber" if epv >= 5 else "red",
                f"{epv:.1f} events per predictor (a guideline is 10).",
                "Remove predictors or collect more events." if epv < 10 else "",
            ),
            Check(
                "proportional_hazards",
                "Hazard ratios constant over time",
                "amber" if abs(worst[0]) > 0.3 else "green",
                f"Largest correlation of a residual with time: {worst[1]} (r = {worst[0]:.2f}). "
                "This is an approximate check; R's cox.zph is the exact test.",
                "A hazard ratio may change over time; interpret it as an average."
                if abs(worst[0]) > 0.3
                else "",
            ),
        ]
    summary_rows = [
        {
            "group": g,
            "n": int((labels == g).sum()),
            "events": int(e[labels == g].sum()),
            "median": curves[g].median,
            "ci_low": curves[g].median_low,
            "ci_high": curves[g].median_high,
        }
        for g in group_names
    ]
    tables = [
        Table(
            "Survival summary",
            [
                ("group", "Group", "text"),
                ("n", "n", "int"),
                ("events", "Events", "int"),
                ("median", "Median time", "num2"),
                ("ci_low", f"{confidence_pct:.0f} % CI low", "num2"),
                ("ci_high", f"{confidence_pct:.0f} % CI high", "num2"),
            ],
            summary_rows,
            note="An empty median means fewer than half of the group had the event.",
        ),
        Table("Cases still followed (at risk)", risk_cols, risk_rows),
    ]
    if cox_rows:
        tables.append(
            Table(
                "Cox model (hazard ratios)",
                [
                    ("term", "Term", "text"),
                    ("hr", "Hazard ratio", "num2"),
                    ("low", "95 % CI low", "num2"),
                    ("high", "95 % CI high", "num2"),
                    ("p", "p", "p"),
                ],
                cox_rows,
                note=f"Global test χ² = {cox_fit.chi2:.2f}, p = {cox_fit.chi2_p:.3g}. "
                "Ties: Breslow (R uses Efron)."
                if cox_fit
                else "",
            )
        )
    chart = _curve_chart(curves)
    report = ctx.report(
        title=f"Survival: {duration}",
        method="Kaplan–Meier estimate"
        + (" with log-rank test" if lr else "")
        + (" and Cox model" if cox_fit else ""),
        values=values,
        template_values={
            "medians": medians,
            "logrank_p": lr.p if lr else None,
            "logrank_df": lr.df if lr else None,
            "logrank_chi2": lr.chi2 if lr else None,
            "cox": cox_rows,
            "confidence_pct": confidence_pct,
            "event": event,
            "event_value": event_value,
        },
        tables=tables,
        checks=checks,
        charts=[chart],
    )
    return {
        "report": report,
        "table": pd.DataFrame(summary_rows),
        "curves": chart,
        "coefficients": pd.DataFrame(cox_rows),
    }
