"""ROC helpers for Predict mode: AUC with DeLong standard error, classification metrics.

Reference values: base R 4.6.2, DeLong written out directly (pROC is not installed):
  f <- glm(vs ~ mpg + am, family = binomial, data = mtcars, control = glm.control(epsilon = 1e-14))
  X <- s[y == 1]; Y <- s[y == 0]; psi <- outer(X, Y, ">") + 0.5 * outer(X, Y, "==")
  auc <- mean(psi); se <- sqrt(var(rowMeans(psi)) / m + var(colMeans(psi)) / n)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from statflow_core.stats.roc import auc_delong, best_threshold, binary_metrics, roc_points

MTCARS = Path(__file__).parents[1] / "reference" / "datasets" / "mtcars.csv"


def _probs():
    df = pd.read_csv(MTCARS)
    X = sm.add_constant(df[["mpg", "am"]].astype(float))
    fit = sm.GLM(df["vs"].astype(float), X, family=sm.families.Binomial()).fit(tol=1e-14)
    return df["vs"].to_numpy(), np.asarray(fit.fittedvalues)


def test_delong_matches_base_r():
    y, p = _probs()
    r = auc_delong(y, p)
    assert r["auc"] == pytest.approx(0.9345238095238095, rel=1e-9)
    assert r["se"] == pytest.approx(0.0407111007800263, rel=1e-6)
    assert r["low"] == pytest.approx(0.8547315182239775, rel=1e-6)
    assert r["high"] == 1.0  # 1.0143 clipped to the possible range


def test_delong_with_ties_matches_base_r():
    df = pd.read_csv(MTCARS)
    r = auc_delong(df["vs"].to_numpy(), np.round(df["mpg"].to_numpy()))
    assert r["auc"] == pytest.approx(0.9007936507936508, rel=1e-9)
    assert r["se"] == pytest.approx(0.0524882785645714, rel=1e-6)


def test_metrics_and_curve():
    y = np.array([1, 1, 1, 0, 0, 0, 0, 1])
    p = np.array([0.9, 0.8, 0.3, 0.6, 0.2, 0.1, 0.4, 0.7])
    m = binary_metrics(y, p, 0.5)
    assert (m["tp"], m["fn"], m["fp"], m["tn"]) == (3, 1, 1, 3)
    assert m["sensitivity"] == 0.75 and m["specificity"] == 0.75 and m["precision"] == 0.75
    assert m["balanced_accuracy"] == 0.75 and m["f1"] == pytest.approx(0.75)
    assert m["brier"] == pytest.approx(np.mean((p - y) ** 2))
    pts = roc_points(y, p)
    assert pts[0] == {"fpr": 0.0, "tpr": 0.0} and pts[-1] == {"fpr": 1.0, "tpr": 1.0}
    none_predicted = binary_metrics(y, p, 0.99)
    assert none_predicted["precision"] is None and none_predicted["f1"] is None


def test_best_threshold_matches_a_brute_force_search():
    rng = np.random.default_rng(3)
    y = rng.integers(0, 2, 300)
    p = np.clip(rng.normal(0.4 + 0.2 * y, 0.2), 0, 1).round(2)
    for rule in ("youden", "f1"):
        t = best_threshold(y, p, rule)

        def score(th, rule=rule):
            m = binary_metrics(y, p, th)
            return m["sensitivity"] + m["specificity"] - 1 if rule == "youden" else (m["f1"] or 0)

        assert score(t) == pytest.approx(max(score(c) for c in np.unique(p)))
