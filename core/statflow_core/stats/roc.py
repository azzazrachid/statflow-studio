"""ROC analysis and classification metrics for binary predictions (Predict mode, ADR 0026).

AUC with the DeLong et al. (1988) variance, computed with mid-ranks (Sun & Xu, 2014) so large test sets
need no n×m matrix. The 95 % interval is AUC ± z·SE clipped to [0, 1].
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats


def _midrank(x: np.ndarray) -> np.ndarray:
    return stats.rankdata(x, method="average")


def auc_delong(y: np.ndarray, score: np.ndarray, level: float = 0.95) -> dict[str, Any]:
    y = np.asarray(y).astype(bool)
    score = np.asarray(score, dtype=float)
    pos, neg = score[y], score[~y]
    m, n = pos.size, neg.size
    if m == 0 or n == 0:
        return {"auc": None, "se": None, "low": None, "high": None}
    tx, ty, tz = _midrank(pos), _midrank(neg), _midrank(np.concatenate([pos, neg]))
    auc = float((tz[:m].sum() - m * (m + 1) / 2) / (m * n))
    v10 = (tz[:m] - tx) / n
    v01 = 1.0 - (tz[m:] - ty) / m
    var = (np.var(v10, ddof=1) / m if m > 1 else 0.0) + (np.var(v01, ddof=1) / n if n > 1 else 0.0)
    se = float(np.sqrt(var))
    z = float(stats.norm.ppf(0.5 + level / 2))
    return {"auc": auc, "se": se, "low": max(0.0, auc - z * se), "high": min(1.0, auc + z * se)}


def binary_metrics(y: np.ndarray, prob: np.ndarray, threshold: float) -> dict[str, Any]:
    """Confusion counts and the metrics reported together (accuracy is never shown alone)."""
    y = np.asarray(y).astype(bool)
    prob = np.asarray(prob, dtype=float)
    pred = prob >= threshold
    tp, tn = int(np.sum(pred & y)), int(np.sum(~pred & ~y))
    fp, fn = int(np.sum(pred & ~y)), int(np.sum(~pred & y))

    def ratio(a: int, b: int) -> float | None:
        return a / b if b else None

    sens, spec, prec = ratio(tp, tp + fn), ratio(tn, tn + fp), ratio(tp, tp + fp)
    f1 = 2 * prec * sens / (prec + sens) if prec is not None and sens is not None and prec + sens else None
    bal = (sens + spec) / 2 if sens is not None and spec is not None else None
    return {
        "n": int(y.size),
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": (tp + tn) / y.size if y.size else None,
        "balanced_accuracy": bal,
        "sensitivity": sens,
        "specificity": spec,
        "precision": prec,
        "f1": f1,
        "brier": float(np.mean((prob - y) ** 2)) if y.size else None,
    }


def roc_points(y: np.ndarray, prob: np.ndarray, max_points: int = 200) -> list[dict[str, float]]:
    """The ROC curve from (0, 0) to (1, 1), thinned to at most ``max_points`` points for charts."""
    y = np.asarray(y).astype(bool)
    order = np.argsort(-np.asarray(prob, dtype=float), kind="mergesort")
    ys, ps = y[order], np.asarray(prob, dtype=float)[order]
    distinct = np.r_[np.where(np.diff(ps))[0], ys.size - 1]
    tps = np.cumsum(ys)[distinct]
    fps = (distinct + 1) - tps
    tpr = np.r_[0.0, tps / max(ys.sum(), 1)]
    fpr = np.r_[0.0, fps / max((~ys).sum(), 1)]
    if tpr.size > max_points:
        keep = np.unique(np.r_[np.linspace(0, tpr.size - 1, max_points).astype(int), tpr.size - 1])
        tpr, fpr = tpr[keep], fpr[keep]
    return [{"fpr": float(a), "tpr": float(b)} for a, b in zip(fpr, tpr, strict=True)]


def best_threshold(y: np.ndarray, prob: np.ndarray, rule: str) -> float:
    """Threshold maximising Youden's J (sensitivity + specificity − 1) or F1 among the observed probabilities
    (predicted event when probability ≥ threshold). Cumulative counts: O(n log n)."""
    y = np.asarray(y).astype(bool)
    prob = np.asarray(prob, dtype=float)
    order = np.argsort(-prob, kind="mergesort")
    ys, ps = y[order], prob[order]
    last = np.r_[np.where(np.diff(ps))[0], ys.size - 1]  # last index of each distinct probability
    tp = np.cumsum(ys)[last].astype(float)
    fp = (last + 1) - tp
    pos, neg = max(ys.sum(), 1), max((~ys).sum(), 1)
    youden = tp / pos - fp / neg
    f1 = 2 * tp / (2 * tp + fp + (pos - tp))
    value = youden if rule == "youden" else f1
    return float(ps[last][int(np.argmax(value))])
