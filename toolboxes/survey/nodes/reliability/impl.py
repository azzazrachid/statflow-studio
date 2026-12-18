"""survey.reliability — Cronbach's α (Feldt CI), standardised α, McDonald's ω total, item statistics."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import numpy as np

from statflow_core.nodes.types import NodeContext
from statflow_core.stats import psychometrics as P
from statflow_core.stats.columns import item_frame
from statflow_core.stats.report import Check, Table


def _scale_bounds() -> Any:
    path = Path(__file__).resolve().parents[1] / "reverse_items" / "impl.py"
    spec = importlib.util.spec_from_file_location("statflow_survey_reverse", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module.scale_bounds


def verdict(alpha: float) -> str:
    if alpha >= 0.9:
        return "excellent"
    if alpha >= 0.8:
        return "good"
    if alpha >= 0.7:
        return "acceptable"
    if alpha >= 0.6:
        return "questionable"
    return "poor"


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    items = list(params["items"] or [])
    reverse = [c for c in (params.get("reverse") or []) if c in items]
    X = item_frame(df, items, ctx)
    if reverse:
        lo, hi = _scale_bounds()(df, reverse, params.get("scale_min"), params.get("scale_max"), ctx)
        for c in reverse:
            X[c] = lo + hi - X[c]
    conf = float(params["confidence"])
    data = X.to_numpy(float)
    a = P.cronbach_alpha(data, conf)
    omega, lam = P.omega_total(np.corrcoef(data, rowvar=False))
    names = [f"{c} (reversed)" if c in reverse else c for c in items]
    rows = [
        {
            "item": name,
            "mean": float(X[c].mean()),
            "sd": float(X[c].std(ddof=1)),
            "r_drop": a.item_total[j],
            "alpha_if_deleted": a.alpha_if_deleted[j],
            "loading": float(lam[j]),
        }
        for j, (c, name) in enumerate(zip(items, names, strict=True))
    ]
    values: dict[str, Any] = {
        "alpha": a.alpha,
        "alpha_std": a.alpha_std,
        "omega": omega,
        "mean_r": a.mean_r,
        "ci_low": a.ci_low,
        "ci_high": a.ci_high,
        "n": a.n,
        "k": a.k,
    }
    for r, c in zip(rows, items, strict=True):
        values[f"items.{c}.r_drop"] = r["r_drop"]
        values[f"items.{c}.alpha_if_deleted"] = r["alpha_if_deleted"]
        values[f"items.{c}.loading"] = r["loading"]
    weakest = min(rows, key=lambda r: r["r_drop"])
    negative = [c for c, r in zip(items, rows, strict=True) if r["r_drop"] < 0]
    checks = [
        Check("items_numeric", "Numeric items", "green", f"{a.k} items, {a.n} complete respondents."),
        Check(
            "same_direction",
            "Items point the same way",
            "red" if negative else "green",
            f"Negative item–total correlation: {', '.join(negative)}."
            if negative
            else "All items correlate positively with the rest.",
            "Reverse-code these items, then check again." if negative else "",
        ),
        Check(
            "enough_items",
            "Enough items",
            "amber" if a.k < 3 else "green",
            f"{a.k} items."
            + (
                " With two items α is only a rough guide; report the inter-item correlation too."
                if a.k < 3
                else ""
            ),
        ),
    ]
    alternatives = []
    if negative:
        alternatives.append(
            {
                "node": "survey.reverse_items",
                "label": "Reverse-code " + ", ".join(negative),
                "params": {"items": negative, "mode": "new"},
                "reason": "These items correlate negatively with the rest of the scale.",
            }
        )
    report = ctx.report(
        title=f"Reliability: {', '.join(items)}",
        method="Cronbach's α and McDonald's ω",
        values=values,
        template_values={
            "verdict": verdict(a.alpha),
            "confidence": conf,
            "weakest": weakest["item"] if a.k > 2 else "",
            "weakest_r": weakest["r_drop"],
            "weakest_alpha": weakest["alpha_if_deleted"],
            "improves": weakest["alpha_if_deleted"] > a.alpha + 0.005,
            "negative": ", ".join(negative),
        },
        tables=[
            Table(
                "Reliability",
                [
                    ("alpha", "Cronbach's α", "bounded"),
                    ("ci_low", "CI low", "bounded"),
                    ("ci_high", "CI high", "bounded"),
                    ("alpha_std", "Standardised α", "bounded"),
                    ("omega", "McDonald's ω", "bounded"),
                    ("mean_r", "Mean inter-item r", "bounded"),
                    ("k", "Items", "int"),
                    ("n", "n", "int"),
                ],
                [values],
                note=f"{round(conf * 100)}% confidence interval of α (Feldt).",
            ),
            Table(
                "Item statistics",
                [
                    ("item", "Item", "text"),
                    ("mean", "Mean", "num2"),
                    ("sd", "SD", "num2"),
                    ("r_drop", "Corrected item–total r", "bounded"),
                    ("alpha_if_deleted", "α if item deleted", "bounded"),
                    ("loading", "Loading (one factor)", "bounded"),
                ],
                rows,
            ),
        ],
        checks=checks,
        alternatives=alternatives,
    )
    import pandas as pd

    return {"report": report, "table": pd.DataFrame(rows)}
