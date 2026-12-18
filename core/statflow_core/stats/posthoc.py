"""Post hoc comparisons after a one-way design. Pair names follow R's TukeyHSD: "later-earlier"."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy import stats


def tukey_hsd(groups: dict[str, np.ndarray], confidence: float = 0.95) -> list[dict[str, Any]]:
    """Tukey–Kramer HSD (Tukey, 1949; Kramer, 1956) with the pooled within-group variance."""
    names = list(groups)
    k = len(names)
    n_total = sum(len(v) for v in groups.values())
    df = n_total - k
    mse = sum(float(np.sum((v - v.mean()) ** 2)) for v in groups.values()) / df
    q_crit = float(stats.studentized_range.ppf(confidence, k, df))
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            xa, xb = groups[a], groups[b]
            diff = float(xb.mean() - xa.mean())
            se = math.sqrt(mse / 2 * (1 / len(xa) + 1 / len(xb)))
            q = abs(diff) / se
            out.append(
                {
                    "comparison": f"{b}-{a}",
                    "diff": diff,
                    "ci_low": diff - q_crit * se,
                    "ci_high": diff + q_crit * se,
                    "statistic": q,
                    "p_adj": float(stats.studentized_range.sf(q, k, df)),
                }
            )
    return out


def games_howell(groups: dict[str, np.ndarray], confidence: float = 0.95) -> list[dict[str, Any]]:
    """Games & Howell (1976): Welch standard errors and df for every pair, studentized-range p."""
    names = list(groups)
    k = len(names)
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            xa, xb = groups[a], groups[b]
            va, vb = xa.var(ddof=1) / len(xa), xb.var(ddof=1) / len(xb)
            diff = float(xb.mean() - xa.mean())
            se = math.sqrt(va + vb)
            df = (va + vb) ** 2 / (va**2 / (len(xa) - 1) + vb**2 / (len(xb) - 1))
            t = diff / se
            q_crit = float(stats.studentized_range.ppf(confidence, k, df)) / math.sqrt(2)
            out.append(
                {
                    "comparison": f"{b}-{a}",
                    "diff": diff,
                    "ci_low": diff - q_crit * se,
                    "ci_high": diff + q_crit * se,
                    "statistic": t,
                    "df": df,
                    "p_adj": float(stats.studentized_range.sf(abs(t) * math.sqrt(2), k, df)),
                }
            )
    return out


def adjust_p(p: list[float], method: str) -> list[float]:
    """Holm, Bonferroni, Benjamini–Hochberg ("BH") or none — same definitions as R's p.adjust."""
    m = len(p)
    if method == "none" or m == 0:
        return list(p)
    if method == "bonferroni":
        return [min(1.0, v * m) for v in p]
    if method == "BH":
        order_desc = sorted(range(m), key=lambda i: p[i], reverse=True)
        out = [0.0] * m
        running = 1.0
        for k, i in enumerate(order_desc):
            rank = m - k
            running = min(running, p[i] * m / rank)
            out[i] = min(1.0, running)
        return out
    order = sorted(range(m), key=lambda i: p[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adjusted[i] = running
    return adjusted
