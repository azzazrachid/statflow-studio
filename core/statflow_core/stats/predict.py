"""Logistic regression in Predict mode: a leakage-safe scikit-learn pipeline (brief §5.5, ADR 0026).

Every step that learns from data (imputation, standardisation, one-hot coding, the model, an optimised
threshold) is fitted on training rows only: inside a ``Pipeline`` for each split or fold. Accuracy is never
reported alone: balanced accuracy, sensitivity, specificity, precision, F1, AUC (DeLong 95 % CI) and the
Brier score come with the test-set n.

scikit-learn ≥ 1.10 names the penalty strength ``alpha`` (= 1 / C) and the mix ``l1_ratio``; the node keeps
the familiar "penalty" and "C" settings and maps them here.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.roc import auc_delong, best_threshold, binary_metrics, roc_points

METRICS = ("auc", "accuracy", "balanced_accuracy", "sensitivity", "specificity", "precision", "f1", "brier")
L1_SOLVERS = ("auto", "saga", "newton-cd")


def model_settings(params: dict[str, Any]) -> dict[str, Any]:
    """The node's penalty / C settings as scikit-learn ``LogisticRegression`` arguments."""
    penalty = params.get("penalty") or "l2"
    c = float(params.get("c") or 1.0)
    alpha = 0.0 if penalty == "none" else 1.0 / c
    l1_ratio = {"none": 0.0, "l2": 0.0, "l1": 1.0}.get(penalty, float(params.get("l1_ratio") or 0.5))
    return {
        "alpha": alpha,
        "l1_ratio": l1_ratio,
        "solver": params.get("solver") or "auto",
        "max_iter": int(params.get("max_iter") or 1000),
        "tol": 1e-8,  # tight, so an unpenalised fit matches the classical (statsmodels / R glm) estimates
        "class_weight": None if (params.get("class_weight") or "none") == "none" else "balanced",
    }


def build_pipeline(numeric: list[str], categorical: list[str], params: dict[str, Any]) -> Any:
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    impute = params.get("missing") == "impute"
    num_steps: list[tuple[str, Any]] = []
    cat_steps: list[tuple[str, Any]] = []
    if impute:
        num_steps.append(("impute", SimpleImputer(strategy="median")))
        cat_steps.append(("impute", SimpleImputer(strategy="most_frequent")))
    if params.get("standardize", True):
        num_steps.append(("scale", StandardScaler()))
    cat_steps.append(("onehot", OneHotEncoder(drop="first", handle_unknown="ignore", sparse_output=False)))
    parts = []
    if numeric:
        parts.append(("num", Pipeline(num_steps) if num_steps else "passthrough", numeric))
    if categorical:
        parts.append(("cat", Pipeline(cat_steps), categorical))
    prep = ColumnTransformer(parts, verbose_feature_names_out=False)
    return Pipeline([("prep", prep), ("model", LogisticRegression(**model_settings(params)))])


def _fit(pipe: Any, X: pd.DataFrame, y: np.ndarray, ctx: NodeContext, seen: set[str]) -> Any:
    from sklearn.exceptions import ConvergenceWarning

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        warnings.simplefilter("ignore", UserWarning)  # unknown categories in a test fold become all-zero rows
        pipe.fit(X, y)
    if any(issubclass(w.category, ConvergenceWarning) for w in caught) and "convergence" not in seen:
        seen.add("convergence")
        ctx.warn("The model did not fully converge: raise 'Max iterations' or use a stronger penalty.")
    return pipe


def _proba(pipe: Any, X: pd.DataFrame) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # a category never seen in training: all-zero dummies
        return np.asarray(pipe.predict_proba(X))[:, 1]


def _threshold(params: dict[str, Any], y_train: np.ndarray, p_train: np.ndarray) -> float:
    rule = params.get("threshold_rule") or "fixed"
    if rule == "fixed":
        return float(params.get("threshold") or 0.5)
    return best_threshold(y_train, p_train, rule)  # chosen on training rows only (no peeking at the test set)


def run_predict(
    df: pd.DataFrame, outcome: str, predictors: list[str], params: dict[str, Any], ctx: NodeContext
) -> dict[str, Any]:
    from sklearn.model_selection import (
        KFold,
        RepeatedKFold,
        RepeatedStratifiedKFold,
        StratifiedKFold,
        train_test_split,
    )

    from statflow_core.stats.columns import level_order

    impute = params.get("missing") == "impute"
    cols = [outcome, *predictors]
    keep = df[outcome].notna() & (True if impute else df[predictors].notna().all(axis=1))
    data = df.loc[keep, cols]
    excluded = int((~keep).sum())
    if excluded:
        ctx.warn(
            f"{excluded} row(s) with a missing outcome were left out."
            if impute
            else f"{excluded} row(s) with missing values in {', '.join(cols)} were left out."
        )
    levels = [str(v) for v in level_order(data[outcome])]
    if len(levels) != 2:
        raise NodeError(
            f"'{outcome}' has {len(levels)} different values; logistic regression needs exactly two.",
            why=f"Values: {', '.join(levels[:8])}.",
            fix="Use Recode to make a yes/no variable, or choose another outcome.",
            code="not_binary",
        )
    event = params.get("event") or levels[1]
    if event not in levels:
        raise NodeError(
            f"'{event}' is not a value of '{outcome}'.",
            why=f"Values: {', '.join(levels)}.",
            fix="Choose the event value again.",
            code="unknown_group",
        )
    other = levels[0] if event == levels[1] else levels[1]
    y = (data[outcome].astype(str) == event).to_numpy(int)
    X = data[predictors]
    forced = set(params.get("categorical") or [])
    categorical = [p for p in predictors if p in forced or not ptypes.is_numeric_dtype(X[p])]
    numeric = [p for p in predictors if p not in categorical]
    X = X.astype({c: str for c in categorical}) if categorical else X
    if categorical and impute:
        X = X.where(df.loc[keep, predictors].notna(), np.nan)  # astype(str) turned NaN into "nan"
    n = int(y.size)
    minority = int(min(y.sum(), n - y.sum()))
    if minority < 2:
        raise NodeError(
            f"Too few cases of one outcome value ({minority}).",
            why="A predictive model needs examples of both values in the training and test data.",
            fix="Use more data, or another outcome.",
            code="too_few_events",
        )

    validation = params.get("validation") or "split"
    stratify = bool(params.get("stratify", True))
    raw_seed = params.get("seed")
    seed = 42 if raw_seed is None else int(raw_seed)
    seen: set[str] = set()
    prob = np.full(n, np.nan)
    role = np.array(["train"] * n, dtype=object)
    per_fold: list[dict[str, Any]] = []
    if validation == "split":
        test_size = float(params.get("test_size") or 0.2)
        idx = np.arange(n)
        try:
            tr, te = train_test_split(
                idx, test_size=test_size, random_state=seed, stratify=y if stratify else None
            )
        except ValueError as exc:
            raise NodeError(
                "The data cannot be split this way.",
                why=str(exc).splitlines()[0],
                fix="Use a larger test size, turn off stratification, or use cross-validation.",
                code="split_failed",
            ) from exc
        if len(set(y[te])) < 2 or len(set(y[tr])) < 2:
            raise NodeError(
                "The test or training rows contain only one outcome value.",
                why="With few events a random split can miss them.",
                fix="Turn on 'Stratify split by outcome', or use cross-validation.",
                code="split_one_class",
            )
        pipe = _fit(build_pipeline(numeric, categorical, params), X.iloc[tr], y[tr], ctx, seen)
        p_train = _proba(pipe, X.iloc[tr])
        threshold = _threshold(params, y[tr], p_train)
        prob[tr], prob[te] = p_train, _proba(pipe, X.iloc[te])
        role[te] = "test"
        test = binary_metrics(y[te], prob[te], threshold)
        roc = auc_delong(y[te], prob[te])
        values: dict[str, Any] = {**test, "auc": roc["auc"], "auc_se": roc["se"], "auc_low": roc["low"]}
        values["auc_high"] = roc["high"]
        values.update(n_train=int(tr.size), n_test=int(te.size), prevalence=float(y[te].mean()))
        curve_y, curve_p = y[te], prob[te]
        final = pipe
    else:
        folds = int(params.get("folds") or 5)
        repeats = int(params.get("repeats") or 5) if validation == "repeated_cv" else 1
        if stratify and folds > minority:
            raise NodeError(
                f"{folds} folds need {folds} cases of each outcome value; the rarer one has {minority}.",
                why="Each fold must contain both values.",
                fix="Use fewer folds.",
                code="too_many_folds",
            )
        if validation == "repeated_cv":
            cls = RepeatedStratifiedKFold if stratify else RepeatedKFold
            splitter = cls(n_splits=folds, n_repeats=repeats, random_state=seed)
        else:
            cls = StratifiedKFold if stratify else KFold
            splitter = cls(n_splits=folds, shuffle=True, random_state=seed)
        sums, counts = np.zeros(n), np.zeros(n)
        for tr, te in splitter.split(X, y):
            pipe = _fit(build_pipeline(numeric, categorical, params), X.iloc[tr], y[tr], ctx, seen)
            p_tr = _proba(pipe, X.iloc[tr])
            p_te = _proba(pipe, X.iloc[te])
            th = _threshold(params, y[tr], p_tr)
            m = binary_metrics(y[te], p_te, th)
            m["auc"] = auc_delong(y[te], p_te)["auc"]
            m["threshold"] = th
            per_fold.append(m)
            sums[te] += p_te
            counts[te] += 1
        prob = sums / counts  # out-of-fold probability (averaged over repeats)
        role[:] = "out-of-fold"
        values = {}
        for k in (*METRICS, "threshold"):
            got = [f[k] for f in per_fold if f[k] is not None]
            values[k] = float(np.mean(got)) if got else None
            values[f"{k}_sd"] = float(np.std(got, ddof=1)) if len(got) > 1 else None
        threshold = values["threshold"]
        values.update(n_train=n, n_test=n, prevalence=float(y.mean()), folds=folds, repeats=repeats)
        values.update({k: None for k in ("auc_se", "auc_low", "auc_high")})
        pooled = binary_metrics(y, prob, threshold)
        values.update({k: pooled[k] for k in ("tp", "tn", "fp", "fn")})
        values["n"] = n
        curve_y, curve_p = y, prob
        final = _fit(build_pipeline(numeric, categorical, params), X, y, ctx, seen)  # coefficients: all rows
    values["n_excluded"] = excluded

    # coefficients of the fitted pipeline (on the standardised scale when standardisation is on)
    model = final.named_steps["model"]
    names = ["(Intercept)", *[str(c) for c in final.named_steps["prep"].get_feature_names_out()]]
    coefs = np.r_[model.intercept_, model.coef_.ravel()]
    coef_rows = [
        {"term": t, "coefficient": float(b), "odds_ratio": float(np.exp(b))}
        for t, b in zip(names, coefs, strict=True)
    ]

    checks = _checks(y, minority, n, len(names) - 1, params, final, X, curve_p)
    out = data.copy()
    out["set"] = role
    out[f"probability_{event}"] = prob
    out["predicted"] = np.where(prob >= threshold, event, other)
    from statflow_core.data.meta import carry

    carry(df, out)
    charts = [_roc_chart(curve_y, curve_p, values["auc"]), _calibration_chart(curve_y, curve_p)]
    return {
        "values": values,
        "coef_rows": coef_rows,
        "data": out,
        "checks": checks,
        "charts": charts,
        "event": event,
        "other": other,
        "threshold": threshold,
        "validation": validation,
        "seed": seed,
        "per_fold": per_fold,
    }


def _checks(
    y: np.ndarray,
    minority: int,
    n: int,
    n_terms: int,
    params: dict[str, Any],
    final: Any,
    X: pd.DataFrame,
    prob: np.ndarray,
) -> list[Any]:
    from statflow_core.stats.report import Check

    out = []
    share = minority / n
    out.append(
        Check(
            "rare_events",
            "Both outcomes are common enough",
            "green" if share >= 0.10 else "amber",
            f"The rarer outcome is {share * 100:.1f}% of the cases.",
            ""
            if share >= 0.10
            else "Keep 'Stratify' on, consider class weight 'balanced', and judge the model by balanced "
            "accuracy and the precision–recall trade-off rather than accuracy.",
        )
    )
    epv = minority / max(n_terms, 1)
    out.append(
        Check(
            "events_per_variable",
            "Enough events per predictor",
            "green" if epv >= 10 else "amber",
            f"{epv:.1f} cases of the rarer outcome per coefficient (10 or more is a common guideline).",
            "" if epv >= 10 else "Use fewer predictors or a stronger penalty.",
        )
    )
    if (params.get("class_weight") or "none") == "balanced":
        out.append(
            Check(
                "calibration",
                "Probabilities are not calibrated",
                "amber",
                "Class weight 'balanced' shifts the predicted probabilities towards the rarer outcome.",
                "Read the calibration plot; use the probabilities for ranking, not as risks.",
            )
        )
    fitted = _proba(final, X)
    separated = bool(np.all((fitted > 0.5) == (y == 1)) and np.min(np.abs(fitted - 0.5)) > 0.49)
    if separated and (params.get("penalty") or "l2") == "none":
        out.append(
            Check(
                "separation",
                "No perfect separation",
                "red",
                "The predictors separate the outcome perfectly; unpenalised coefficients grow without limit.",
                "Use a penalty (L2 is the usual choice).",
            )
        )
    return out


def _roc_chart(y: np.ndarray, prob: np.ndarray, auc: float | None) -> dict[str, Any]:
    from statflow_core.stats.palette import ACCENT, SCHEMA

    pts = roc_points(y, prob)
    return {
        "$schema": SCHEMA,
        "description": "ROC curve",
        "title": {
            "text": "ROC curve" + (f" (AUC = {auc:.3f})" if auc is not None else ""),
            "anchor": "start",
        },
        "width": "container",
        "height": 240,
        "layer": [
            {
                "data": {"values": [{"fpr": 0, "tpr": 0}, {"fpr": 1, "tpr": 1}]},
                "mark": {"type": "line", "strokeDash": [4, 4], "color": "#999999"},
                "encoding": {
                    "x": {"field": "fpr", "type": "quantitative"},
                    "y": {"field": "tpr", "type": "quantitative"},
                },
            },
            {
                "data": {"values": pts},
                "mark": {"type": "line", "color": ACCENT, "interpolate": "step-after"},
                "encoding": {
                    "x": {
                        "field": "fpr",
                        "type": "quantitative",
                        "title": "1 − specificity (false-positive rate)",
                    },
                    "y": {
                        "field": "tpr",
                        "type": "quantitative",
                        "title": "Sensitivity (true-positive rate)",
                    },
                },
            },
        ],
    }


def _calibration_chart(y: np.ndarray, prob: np.ndarray, bins: int = 10) -> dict[str, Any]:
    from statflow_core.stats.palette import ACCENT, SCHEMA

    edges = np.linspace(0, 1, bins + 1)
    which = np.clip(np.digitize(prob, edges[1:-1]), 0, bins - 1)
    rows = []
    for b in range(bins):
        mask = which == b
        if mask.any():
            rows.append(
                {
                    "predicted": float(prob[mask].mean()),
                    "observed": float(y[mask].mean()),
                    "n": int(mask.sum()),
                }
            )
    return {
        "$schema": SCHEMA,
        "description": "Calibration plot",
        "title": {"text": "Calibration (predicted vs observed)", "anchor": "start"},
        "width": "container",
        "height": 240,
        "layer": [
            {
                "data": {"values": [{"predicted": 0, "observed": 0}, {"predicted": 1, "observed": 1}]},
                "mark": {"type": "line", "strokeDash": [4, 4], "color": "#999999"},
                "encoding": {
                    "x": {"field": "predicted", "type": "quantitative"},
                    "y": {"field": "observed", "type": "quantitative"},
                },
            },
            {
                "data": {"values": rows},
                "mark": {"type": "line", "point": True, "color": ACCENT},
                "encoding": {
                    "x": {
                        "field": "predicted",
                        "type": "quantitative",
                        "title": "Mean predicted probability",
                    },
                    "y": {"field": "observed", "type": "quantitative", "title": "Observed share of events"},
                    "tooltip": [{"field": "n", "title": "Cases"}],
                },
            },
        ],
    }
