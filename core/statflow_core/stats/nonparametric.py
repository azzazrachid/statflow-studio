"""Rank-based tests written out so their conventions match R's stats package exactly.

- Mann–Whitney: W = rank sum of the first group − n₁(n₁+1)/2 (R's ``wilcox.test`` statistic).
- Wilcoxon signed-rank: V = sum of ranks of positive differences; zero differences are dropped.
- ``method="auto"``: exact distribution when both samples < 50 and there are no ties (or zeros);
  otherwise the normal approximation with tie correction and (optional) continuity correction.
- Dunn (1964) z with tie correction; Kendall's τ-b z-statistic with tie-corrected variance.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import stats

Alternative = str  # "two-sided" | "greater" | "less"


@dataclass
class RankResult:
    statistic: float
    p: float
    method: str  # "exact" | "normal approximation"
    z: float | None = None


def _normal_p(z: float, alternative: Alternative) -> float:
    if alternative == "greater":
        return float(stats.norm.sf(z))
    if alternative == "less":
        return float(stats.norm.cdf(z))
    return float(min(1.0, 2 * min(stats.norm.cdf(z), stats.norm.sf(z))))


def _correction(diff: float, alternative: Alternative, continuity: bool) -> float:
    if not continuity:
        return 0.0
    if alternative == "two-sided":
        return float(np.sign(diff) * 0.5)
    return 0.5 if alternative == "greater" else -0.5


def _tie_sizes(x: np.ndarray) -> np.ndarray:
    _, counts = np.unique(x, return_counts=True)
    return counts[counts > 1].astype(float)


def mann_whitney(
    x: np.ndarray,
    y: np.ndarray,
    alternative: Alternative = "two-sided",
    method: str = "auto",
    continuity: bool = True,
) -> RankResult:
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    n1, n2 = len(x), len(y)
    ranks = stats.rankdata(np.concatenate([x, y]))
    w = float(ranks[:n1].sum() - n1 * (n1 + 1) / 2)
    ties = _tie_sizes(np.concatenate([x, y]))
    exact = method == "exact" or (method == "auto" and n1 < 50 and n2 < 50 and ties.size == 0)
    if exact:
        res = stats.mannwhitneyu(x, y, alternative=alternative, method="exact")
        return RankResult(w, float(res.pvalue), "exact")
    n = n1 + n2
    diff = w - n1 * n2 / 2
    sigma = math.sqrt(n1 * n2 / 12 * ((n + 1) - float(np.sum(ties**3 - ties)) / (n * (n - 1))))
    z = (diff - _correction(diff, alternative, continuity)) / sigma
    return RankResult(w, _normal_p(z, alternative), "normal approximation", z)


def _signrank_exact_cdf(n: int) -> np.ndarray:
    """P(V ≤ v) for v = 0 … n(n+1)/2 under H0 (no ties), by dynamic programming over the ranks."""
    top = n * (n + 1) // 2
    counts = np.zeros(top + 1)
    counts[0] = 1
    for k in range(1, n + 1):
        counts[k:] = counts[k:] + counts[: top + 1 - k].copy()
    return np.cumsum(counts) / 2**n


def wilcoxon_signed_rank(
    d: np.ndarray, alternative: Alternative = "two-sided", method: str = "auto", continuity: bool = True
) -> RankResult:
    d = np.asarray(d, float)
    zeros = int(np.sum(d == 0))
    d = d[d != 0]
    n = len(d)
    if n == 0:
        return RankResult(0.0, 1.0, "exact")
    ranks = stats.rankdata(np.abs(d))
    v = float(ranks[d > 0].sum())
    ties = _tie_sizes(np.abs(d))
    exact = method == "exact" or (method == "auto" and n < 50 and ties.size == 0 and zeros == 0)
    if exact:
        cdf = _signrank_exact_cdf(n)
        vi = round(v)
        p_le = float(cdf[vi])
        p_ge = float(1 - cdf[vi - 1]) if vi > 0 else 1.0
        if alternative == "greater":
            p = p_ge
        elif alternative == "less":
            p = p_le
        else:
            p = min(1.0, 2 * min(p_le, p_ge))
        return RankResult(v, p, "exact")
    diff = v - n * (n + 1) / 4
    sigma = math.sqrt(n * (n + 1) * (2 * n + 1) / 24 - float(np.sum(ties**3 - ties)) / 48)
    z = (diff - _correction(diff, alternative, continuity)) / sigma
    return RankResult(v, _normal_p(z, alternative), "normal approximation", z)


def dunn(groups: dict[str, np.ndarray]) -> list[dict[str, Any]]:
    """All pairwise Dunn z-tests (later group minus earlier group), unadjusted two-sided p."""
    names = list(groups)
    y = np.concatenate([groups[g] for g in names])
    labels = np.concatenate([[g] * len(groups[g]) for g in names])
    ranks = stats.rankdata(y)
    n = len(y)
    ties = _tie_sizes(y)
    tie_term = float(np.sum(ties**3 - ties)) / (12 * (n - 1))
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            ra, rb = ranks[labels == a].mean(), ranks[labels == b].mean()
            na, nb = len(groups[a]), len(groups[b])
            se = math.sqrt((n * (n + 1) / 12 - tie_term) * (1 / na + 1 / nb))
            z = (rb - ra) / se
            out.append(
                {
                    "a": a,
                    "b": b,
                    "mean_rank_diff": float(rb - ra),
                    "z": float(z),
                    "p": float(2 * stats.norm.sf(abs(z))),
                }
            )
    return out


def kendall_tau_b(x: np.ndarray, y: np.ndarray) -> tuple[float, float, float]:
    """τ-b, its z statistic (tie-corrected variance, no continuity correction) and two-sided p, as R."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    n = len(x)
    tau = float(stats.kendalltau(x, y, variant="b").statistic)
    tx, ty = _tie_sizes(x), _tie_sizes(y)
    n0 = n * (n - 1) / 2
    n1 = float(np.sum(tx * (tx - 1))) / 2
    n2 = float(np.sum(ty * (ty - 1))) / 2
    s = tau * math.sqrt((n0 - n1) * (n0 - n2))
    v0 = n * (n - 1) * (2 * n + 5)
    vt = float(np.sum(tx * (tx - 1) * (2 * tx + 5)))
    vu = float(np.sum(ty * (ty - 1) * (2 * ty + 5)))
    v1 = float(np.sum(tx * (tx - 1))) * float(np.sum(ty * (ty - 1)))
    v2 = float(np.sum(tx * (tx - 1) * (tx - 2))) * float(np.sum(ty * (ty - 1) * (ty - 2)))
    var_s = (v0 - vt - vu) / 18 + v1 / (2 * n * (n - 1)) + (v2 / (9 * n * (n - 1) * (n - 2)) if n > 2 else 0)
    z = s / math.sqrt(var_s)
    return tau, z, float(2 * stats.norm.sf(abs(z)))
