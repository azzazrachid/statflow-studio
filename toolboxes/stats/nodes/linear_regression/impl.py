"""stats.linear_regression — OLS with treatment-coded categories, standardised betas and diagnostics."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats import assumptions
from statflow_core.stats.apa import num, p_text, significant
from statflow_core.stats.columns import complete, numeric, require
from statflow_core.stats.models import design_matrix, fit_ols, vif
from statflow_core.stats.report import Check, Table

MAX_POINTS = 5000  # points drawn in the residual plot; the model itself uses every row


def residual_chart(fitted: np.ndarray, resid: np.ndarray) -> dict[str, Any]:
    fitted, resid = np.asarray(fitted, dtype=float), np.asarray(resid, dtype=float)
    n = len(fitted)
    if n > MAX_POINTS:
        keep = np.sort(np.random.default_rng(2027).choice(n, MAX_POINTS, replace=False))
        fitted, resid = fitted[keep], resid[keep]
    return {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "description": "Residuals against fitted values"
        + (f" (a random sample of {MAX_POINTS} of {n} points)" if n > MAX_POINTS else ""),
        "title": "Residuals vs fitted (look for no pattern)",
        "width": "container",
        "height": 220,
        "data": {
            "values": [{"fitted": float(f), "residual": float(r)} for f, r in zip(fitted, resid, strict=True)]
        },
        "layer": [
            {
                "mark": {"type": "point", "filled": True, "opacity": 0.6, "color": "#0072B2"},
                "encoding": {
                    "x": {"field": "fitted", "type": "quantitative", "title": "Fitted value"},
                    "y": {"field": "residual", "type": "quantitative", "title": "Residual"},
                },
            },
            {
                "mark": {"type": "rule", "color": "#888", "strokeDash": [4, 4]},
                "encoding": {"y": {"datum": 0}},
            },
        ],
    }


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    outcome = require(df, params["outcome"], "outcome")
    predictors = [p for p in params["predictors"] if p != outcome]
    if not predictors:
        raise NodeError(
            "Choose at least one predictor.",
            why="A regression explains the outcome with predictors.",
            fix="Pick one or more predictors in the inspector.",
            code="missing_parameter",
        )
    for p in predictors:
        require(df, p, "predictor")
    data = complete(df, [outcome, *predictors], ctx)
    y = numeric(data, outcome, "outcome").to_numpy(float)
    d = design_matrix(data, predictors, list(params["categorical"]))
    fit = fit_ols(y, d)
    res = fit["res"]
    conf = params["confidence"]
    ci = res.conf_int(1 - conf)
    sd_y = float(np.std(y, ddof=1))
    vifs = vif(d.X)
    coef_rows = []
    values: dict[str, Any] = {}
    for j, term in enumerate(d.terms):
        sd_x = float(np.std(d.X[:, j], ddof=1)) if j else 0.0
        row = {
            "term": term,
            "b": res.params[j],
            "se": res.bse[j],
            "t": res.tvalues[j],
            "p": res.pvalues[j],
            "ci_low": ci[j, 0],
            "ci_high": ci[j, 1],
            "beta": res.params[j] * sd_x / sd_y if j else None,
            "vif": vifs[j],
        }
        coef_rows.append(row)
        for k in ("b", "se", "t", "p", "ci_low", "ci_high", "beta", "vif"):
            values[f"coef.{term}.{k}"] = row[k]
    n, k = fit["n"], fit["k"]
    cooks = fit["cooks"]
    values.update(
        {
            "r2": float(res.rsquared),
            "adj_r2": float(res.rsquared_adj),
            "f": float(res.fvalue),
            "df1": float(res.df_model),
            "df2": float(res.df_resid),
            "p": float(res.f_pvalue),
            "sigma": float(np.sqrt(res.scale)),
            "aic": fit["aic"],
            "n": n,
            "max_cooks": float(cooks.max()),
        }
    )
    # diagnostics
    checks = [
        assumptions.normality(
            {"residuals": res.resid}, "a transformation of the outcome (e.g. log)", "residuals"
        )
    ]
    if k > 1:
        from statsmodels.stats.diagnostic import het_breuschpagan

        _, bp_p, _, _ = het_breuschpagan(res.resid, d.X)
        values["breusch_pagan_p"] = float(bp_p)
        checks.append(
            Check(
                "homoscedasticity",
                "Even spread of errors",
                "green" if bp_p >= 0.05 else "amber",
                f"Breusch–Pagan test, {p_text(bp_p)}."
                + (
                    ""
                    if bp_p >= 0.05
                    else " The errors are larger for some predicted values; p-values may be too optimistic."
                ),
                "" if bp_p >= 0.05 else "Look at the residual plot; consider transforming the outcome.",
            )
        )
    worst_vif = max((v for v in vifs[1:] if v is not None), default=1.0)
    if len(d.terms) > 2:
        status = "green" if worst_vif < 5 else "amber" if worst_vif < 10 else "red"
        checks.append(
            Check(
                "multicollinearity",
                "Predictors not too similar",
                status,
                f"Largest VIF = {num(worst_vif)} (below 5 is fine, above 10 is a problem).",
                "" if status == "green" else "Remove or combine predictors that measure the same thing.",
            )
        )
    n_infl = int(np.sum(cooks > 4 / n))
    status = (
        "green"
        if cooks.max() < 1 and n_infl <= max(1, round(0.05 * n))
        else "amber"
        if cooks.max() < 1
        else "red"
    )
    checks.append(
        Check(
            "influence",
            "No single row drives the result",
            status,
            f"Largest Cook's distance = {num(cooks.max())}; {n_infl} row(s) above 4/n.",
            "" if status == "green" else "Check the most influential rows (see 'Data with predictions').",
        )
    )
    if n < 10 * (k - 1):
        checks.append(
            Check(
                "sample_size",
                "Enough data for the predictors",
                "amber",
                f"{n} rows for {k - 1} coefficient(s); about 10 rows per coefficient is a common minimum.",
            )
        )
    # coefficients for the plain-language sentences in the template (numbers only from the fit)
    coefs = []
    for row in coef_rows[1:]:
        term = row["term"]
        src = d.source[d.terms.index(term)]
        level = term[len(src) + 1 : -1] if src in d.reference else None
        coefs.append(
            {
                "term": term,
                "src": src,
                "level": level,
                "ref": d.reference.get(src),
                "b": row["b"],
                "p": row["p"],
            }
        )
    strongest = max(coef_rows[1:], key=lambda r: abs(r["t"]))
    top = {"term": strongest["term"], "b": strongest["b"]} if strongest["p"] < 0.05 else None
    out_data = data.copy()
    out_data["predicted"] = res.fittedvalues
    out_data["residual"] = res.resid
    out_data["cooks_distance"] = cooks
    carry(df, out_data)
    coef_df = pd.DataFrame(coef_rows)
    report = ctx.report(
        title=f"{outcome} ~ {' + '.join(predictors)}",
        method="Linear regression (OLS)",
        values=values,
        template_values={
            "outcome": outcome,
            "significant": significant(values["p"]),
            "coefs": coefs,
            "top": top,
        },
        tables=[
            Table(
                "Coefficients",
                [
                    ("term", "Term", "text"),
                    ("b", "B", "num3"),
                    ("se", "SE", "num3"),
                    ("beta", "β", "num2"),
                    ("t", "t", "num2"),
                    ("p", "p", "p"),
                    ("ci_low", "CI low", "num3"),
                    ("ci_high", "CI high", "num3"),
                    ("vif", "VIF", "num2"),
                ],
                coef_rows,
                note=f"{round(conf * 100)}% confidence intervals. β = standardised coefficient."
                + (
                    " Reference levels: " + ", ".join(f"{k} = {v}" for k, v in d.reference.items()) + "."
                    if d.reference
                    else ""
                ),
            ),
            Table(
                "Model fit",
                [
                    ("r2", "R²", "bounded"),
                    ("adj_r2", "Adjusted R²", "bounded"),
                    ("f", "F", "num2"),
                    ("df1", "df₁", "int"),
                    ("df2", "df₂", "int"),
                    ("p", "p", "p"),
                    ("sigma", "Residual SE", "num2"),
                    ("aic", "AIC", "num2"),
                    ("n", "N", "int"),
                ],
                [values],
            ),
        ],
        checks=checks,
        charts=[residual_chart(res.fittedvalues, res.resid)],
    )
    return {"report": report, "table": coef_df, "data": out_data}
