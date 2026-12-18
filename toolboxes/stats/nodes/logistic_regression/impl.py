"""stats.logistic_regression — binomial GLM (logit), Wald odds-ratio CIs, pseudo-R², classification table."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.apa import num, p_text, significant
from statflow_core.stats.columns import complete, level_order, require
from statflow_core.stats.models import design_matrix, fit_logit, vif
from statflow_core.stats.report import Check, Table


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    outcome = require(df, params["outcome"], "outcome")
    predictors = [p for p in params["predictors"] if p != outcome]
    if not predictors:
        raise NodeError(
            "Choose at least one predictor.",
            why="The model explains the outcome with predictors.",
            fix="Pick one or more predictors in the inspector.",
            code="missing_parameter",
        )
    for p in predictors:
        require(df, p, "predictor")
    data = complete(df, [outcome, *predictors], ctx)
    levels = [str(v) for v in level_order(data[outcome])]
    if len(levels) != 2:
        raise NodeError(
            f"'{outcome}' has {len(levels)} different values; logistic regression needs exactly two.",
            why=f"Values: {', '.join(levels[:8])}.",
            fix="Use Recode to make a yes/no variable, or choose another outcome.",
            code="not_binary",
        )
    event = params["event"] or levels[1]
    if event not in levels:
        raise NodeError(
            f"'{event}' is not a value of '{outcome}'.",
            why=f"Values: {', '.join(levels)}.",
            fix="Choose the event value again.",
            code="unknown_group",
        )
    other = levels[0] if event == levels[1] else levels[1]
    y = (data[outcome].astype(str) == event).to_numpy(float)
    d = design_matrix(data, predictors, list(params["categorical"]))
    res = fit_logit(y, d)
    conf = params["confidence"]
    zc = float(stats.norm.ppf(0.5 + conf / 2))
    n = len(y)
    coef_rows = []
    values: dict[str, Any] = {}
    for j, term in enumerate(d.terms):
        b, se = float(res.params[j]), float(res.bse[j])
        row = {
            "term": term,
            "b": b,
            "se": se,
            "z": float(res.tvalues[j]),
            "p": float(res.pvalues[j]),
            "or": math.exp(b),
            "or_ci_low": math.exp(b - zc * se),
            "or_ci_high": math.exp(b + zc * se),
        }
        coef_rows.append(row)
        for k in ("b", "se", "z", "p", "or", "or_ci_low", "or_ci_high"):
            values[f"coef.{term}.{k}"] = row[k]
    dev, null_dev = float(res.deviance), float(res.null_deviance)
    lr = null_dev - dev
    df_model = len(d.terms) - 1
    prob = np.asarray(res.fittedvalues)
    pred = prob >= params["threshold"]
    actual = y == 1
    tp, tn = int(np.sum(pred & actual)), int(np.sum(~pred & ~actual))
    fp, fn = int(np.sum(pred & ~actual)), int(np.sum(~pred & actual))
    ll_null = -null_dev / 2
    cox_snell = 1 - math.exp((dev - null_dev) / n)
    values.update(
        {
            "n": n,
            "n_event": int(actual.sum()),
            "deviance": dev,
            "null_deviance": null_dev,
            "lr_chi2": lr,
            "df_model": df_model,
            "p": float(stats.chi2.sf(lr, df_model)),
            "aic": float(res.aic),
            "mcfadden_r2": 1 - dev / null_dev,
            "nagelkerke_r2": cox_snell / (1 - math.exp(2 * ll_null / n)),
            "accuracy": (tp + tn) / n,
            "sensitivity": tp / (tp + fn) if tp + fn else None,
            "specificity": tn / (tn + fp) if tn + fp else None,
            "baseline": max(actual.mean(), 1 - actual.mean()),
        }
    )
    checks = []
    epv = min(actual.sum(), n - actual.sum()) / max(df_model, 1)
    checks.append(
        Check(
            "events_per_variable",
            "Enough events per predictor",
            "green" if epv >= 10 else "amber",
            f"{epv:.1f} cases of the rarer outcome per coefficient (10 or more is a common guideline).",
        )
    )
    vifs = vif(d.X)
    if len(d.terms) > 2:
        worst = max(v for v in vifs[1:] if v is not None)
        status = "green" if worst < 5 else "amber" if worst < 10 else "red"
        checks.append(
            Check(
                "multicollinearity",
                "Predictors not too similar",
                status,
                f"Largest VIF = {num(worst)}.",
                "" if status == "green" else "Remove overlapping predictors.",
            )
        )
    sentences = []
    for row in coef_rows[1:]:
        term = row["term"]
        src = d.source[d.terms.index(term)]
        if src in d.reference:
            what = f"{src} = {term[len(src) + 1 : -1]} (compared with {d.reference[src]})"
        else:
            what = f"each extra unit of {term}"
        sentences.append(
            f"For {what}, the odds of {event} are multiplied by {num(row['or'])} "
            f"({p_text(row['p'])}{'' if row['p'] < 0.05 else ', not clear'})."
        )
    strongest = max(coef_rows[1:], key=lambda r: abs(r["z"]))
    top = (
        f"{strongest['term']} changes the chance of {outcome} = {event}: higher {strongest['term']} makes it "
        f"{'more' if strongest['b'] > 0 else 'less'} likely (odds ratio {num(strongest['or'])})"
    )
    out = data.copy()
    out[f"probability_{event}"] = prob
    out["predicted"] = np.where(pred, event, other)
    carry(df, out)
    report = ctx.report(
        title=f"{outcome} = {event} ~ {' + '.join(predictors)}",
        method="Logistic regression",
        values=values,
        template_values={
            "outcome": outcome,
            "event": event,
            "significant": significant(values["p"]),
            "coefs": sentences,
            "top": top,
            "threshold": params["threshold"],
        },
        tables=[
            Table(
                "Coefficients",
                [
                    ("term", "Term", "text"),
                    ("b", "B", "num3"),
                    ("se", "SE", "num3"),
                    ("z", "z", "num2"),
                    ("p", "p", "p"),
                    ("or", "Odds ratio", "num3"),
                    ("or_ci_low", "CI low", "num3"),
                    ("or_ci_high", "CI high", "num3"),
                ],
                coef_rows,
                note=f"Odds ratios with {round(conf * 100)}% Wald confidence intervals. "
                f"Event: {outcome} = {event}.",
            ),
            Table(
                "Classification",
                [
                    ("actual", "Actual", "text"),
                    ("pred_event", f"Predicted {event}", "int"),
                    ("pred_other", f"Predicted {other}", "int"),
                ],
                [
                    {"actual": event, "pred_event": tp, "pred_other": fn},
                    {"actual": other, "pred_event": fp, "pred_other": tn},
                ],
                note=f"Threshold {params['threshold']:g}. Accuracy {values['accuracy'] * 100:.1f}%.",
            ),
        ],
        checks=checks,
    )
    return {"report": report, "table": pd.DataFrame(coef_rows), "data": out}
