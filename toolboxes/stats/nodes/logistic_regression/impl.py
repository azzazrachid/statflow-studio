"""stats.logistic_regression.

Explain: binomial GLM (logit), Wald odds-ratio CIs, pseudo-R², classification table.
Predict: a leakage-safe scikit-learn pipeline tested on rows it did not learn from (stats.predict).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from statflow_core.data.meta import carry
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.apa import num, significant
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
    if params.get("mode") == "predict":
        return _predict(df, outcome, predictors, params, ctx)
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
                "or": row["or"],
                "p": row["p"],
            }
        )
    strongest = max(coef_rows[1:], key=lambda r: abs(r["z"]))
    top = {"term": strongest["term"], "b": strongest["b"], "or": strongest["or"]}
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
            "coefs": coefs,
            "top": top,
            "threshold": params["threshold"],
            "mode": "explain",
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


def _predict(
    df: pd.DataFrame, outcome: str, predictors: list[str], params: dict[str, Any], ctx: NodeContext
) -> dict[str, Any]:
    from statflow_core.stats.predict import run_predict

    r = run_predict(df, outcome, predictors, params, ctx)
    v, event, other = r["values"], r["event"], r["other"]
    cv = r["validation"] != "split"
    rows = []
    for key, label in (
        ("auc", "AUC"),
        ("balanced_accuracy", "Balanced accuracy"),
        ("sensitivity", "Sensitivity (recall)"),
        ("specificity", "Specificity"),
        ("precision", "Precision"),
        ("f1", "F1"),
        ("brier", "Brier score"),
        ("accuracy", "Accuracy"),
    ):
        row: dict[str, Any] = {"metric": label, "value": v[key]}
        if cv:
            row["sd"] = v.get(f"{key}_sd")
        elif key == "auc":
            row["low"], row["high"] = v["auc_low"], v["auc_high"]
        rows.append(row)
    columns = [("metric", "Metric", "text"), ("value", "Value", "num3")]
    columns += (
        [("sd", "SD across folds", "num3")]
        if cv
        else [("low", "CI low", "num3"), ("high", "CI high", "num3")]
    )
    where = (
        f"Mean over {v['folds']}-fold cross-validation × {v['repeats']} (n = {v['n']})."
        if cv
        else f"Test set: {v['n_test']} of {v['n_test'] + v['n_train']} cases (seed {r['seed']}). "
        "AUC 95% CI: DeLong."
    )
    report = ctx.report(
        title=f"Predict {outcome} = {event} from {' + '.join(predictors)}",
        method="Logistic regression (Predict)",
        values=v,
        template_values={
            "mode": "predict",
            "outcome": outcome,
            "event": event,
            "validation": r["validation"],
            "threshold": r["threshold"],
            "penalty": params.get("penalty") or "l2",
            "c": float(params.get("c") or 1.0),
            "seed": r["seed"],
            "folds": v.get("folds"),
            "repeats": v.get("repeats", 1),
        },
        tables=[
            Table("Performance on unseen cases", columns, rows, note=where),
            Table(
                "Confusion matrix",
                [
                    ("actual", "Actual", "text"),
                    ("pred_event", f"Predicted {event}", "int"),
                    ("pred_other", f"Predicted {other}", "int"),
                ],
                [
                    {"actual": event, "pred_event": v["tp"], "pred_other": v["fn"]},
                    {"actual": other, "pred_event": v["fp"], "pred_other": v["tn"]},
                ],
                note=f"Threshold {r['threshold']:.3g}"
                + (" (out-of-fold probabilities, all cases)." if cv else " (test set)."),
            ),
            Table(
                "Coefficients",
                [
                    ("term", "Term", "text"),
                    ("coefficient", "Coefficient", "num3"),
                    ("odds_ratio", "Odds ratio", "num3"),
                ],
                r["coef_rows"],
                note="Fitted on "
                + ("all rows" if cv else "the training rows")
                + (
                    ", per standard deviation of numeric predictors"
                    if params.get("standardize", True)
                    else ""
                )
                + ". In Predict mode there are no p-values: use Explain to test effects.",
            ),
        ],
        checks=r["checks"],
        charts=r["charts"],
    )
    return {"report": report, "table": pd.DataFrame(r["coef_rows"]), "data": r["data"]}
