"""Survival estimates for time-to-event data: Kaplan–Meier with Greenwood bands, the log-rank test and Cox.

All functions take plain arrays (times, event indicators 0/1, group labels) and return dataclasses, so the
node and the tests use the same code. Formulas follow Klein & Moeschberger (2003); the log-rank test is the
`survdiff` one and the Cox fit uses statsmodels' `PHReg` (Breslow ties, unlike R's Efron default).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import stats as sps


@dataclass
class Curve:
    times: list[float] = field(default_factory=list)  # event times
    survival: list[float] = field(default_factory=list)
    lower: list[float] = field(default_factory=list)
    upper: list[float] = field(default_factory=list)
    n_risk: list[int] = field(default_factory=list)
    n_events: list[int] = field(default_factory=list)
    median: float | None = None
    median_low: float | None = None
    median_high: float | None = None

    def at(self, t: float) -> float:
        """Survival just after time ``t`` (1 before the first event)."""
        s = 1.0
        for ti, si in zip(self.times, self.survival, strict=True):
            if ti > t:
                break
            s = si
        return s

    def at_risk(self, t: float) -> int:
        """Cases still followed at time ``t`` (before its events)."""
        risk = self.n_risk[0] + self.n_events[0] if self.times else 0
        for ti, ni, di in zip(self.times, self.n_risk, self.n_events, strict=True):
            if ti >= t:
                return ni + di if ti == t else ni
            risk = ni
        return 0 if self.times and t > self.times[-1] else risk


def kaplan_meier(times: np.ndarray, events: np.ndarray, confidence: float = 0.95) -> Curve:
    """Kaplan–Meier estimate; confidence bands on log(S) (R survfit's default conf.type = "log")."""
    times = np.asarray(times, dtype=float)
    events = np.asarray(events, dtype=int)
    z = float(sps.norm.ppf(0.5 + confidence / 2))
    curve = Curve()
    n = len(times)
    survival, var_sum = 1.0, 0.0
    for t in np.unique(times[events == 1]):
        at_risk = int((times >= t).sum())
        deaths = int(((times == t) & (events == 1)).sum())
        if at_risk == 0:
            continue
        survival *= 1 - deaths / at_risk
        if at_risk > deaths:
            var_sum += deaths / (at_risk * (at_risk - deaths))
        se = survival * np.sqrt(var_sum)
        # log transform: S * exp(±z * se / S); S = 0 gives the degenerate band [0, 0]
        if survival > 0:
            lower, upper = survival * np.exp(-z * se / survival), survival * np.exp(z * se / survival)
        else:
            lower = upper = 0.0
        curve.times.append(float(t))
        curve.survival.append(float(survival))
        curve.lower.append(float(min(max(lower, 0.0), 1.0)))
        curve.upper.append(float(min(max(upper, 0.0), 1.0)))
        curve.n_risk.append(at_risk - deaths)
        curve.n_events.append(deaths)
    if curve.survival:
        below = [i for i, s in enumerate(curve.survival) if s <= 0.5]
        if below:
            i = below[0]
            curve.median = curve.times[i]
            low = [curve.times[j] for j in range(len(curve.times)) if curve.lower[j] <= 0.5]
            high = [curve.times[j] for j in range(len(curve.times)) if curve.upper[j] <= 0.5]
            curve.median_low = low[0] if low else None
            curve.median_high = high[0] if high else None
    _ = n
    return curve


@dataclass
class LogRank:
    chi2: float
    df: int
    p: float
    groups: list[str]
    observed: list[int]
    expected: list[float]


def logrank(times: np.ndarray, events: np.ndarray, groups: np.ndarray) -> LogRank:
    """The k-sample log-rank test (as R's survdiff): chi-square on the k - 1 degrees of freedom."""
    labels = sorted({str(g) for g in groups})
    k = len(labels)
    index = {g: i for i, g in enumerate(labels)}
    idx = np.array([index[str(g)] for g in groups])
    times = np.asarray(times, dtype=float)
    events = np.asarray(events, dtype=int)
    obs = np.zeros(k)
    exp = np.zeros(k)
    V = np.zeros((k, k))
    for t in np.unique(times[events == 1]):
        at_risk = times >= t
        n = float(at_risk.sum())
        d = float(((times == t) & (events == 1)).sum())
        n_k = np.array([float((at_risk & (idx == g)).sum()) for g in range(k)])
        d_k = np.array([float(((times == t) & (events == 1) & (idx == g)).sum()) for g in range(k)])
        obs += d_k
        exp += d * n_k / n
        share = n_k / n
        if n > 1:
            V += d * (np.diag(share) - np.outer(share, share)) * (n - d) / (n - 1)
    diff = obs - exp
    # last group dropped (the rows of diff sum to 0)
    Vr, dr = V[:-1, :-1], diff[:-1]
    chi2 = float(dr @ np.linalg.pinv(Vr) @ dr) if k > 1 else 0.0
    df = max(k - 1, 1)
    return LogRank(
        chi2=chi2,
        df=df,
        p=float(sps.chi2.sf(chi2, df)),
        groups=labels,
        observed=[int(v) for v in obs],
        expected=[float(v) for v in exp],
    )


@dataclass
class Cox:
    terms: list[str] = field(default_factory=list)
    coef: list[float] = field(default_factory=list)
    se: list[float] = field(default_factory=list)
    p: list[float] = field(default_factory=list)
    chi2: float = 0.0
    chi2_p: float = 0.0
    # Pearson r of the scaled Schoenfeld residuals with rank(time): a rough proportional-hazards check
    ph_r: list[float] = field(default_factory=list)

    def hr(self) -> list[float]:
        return [float(np.exp(b)) for b in self.coef]


def cox(times: np.ndarray, events: np.ndarray, X: pd.DataFrame) -> Cox:
    """Cox proportional-hazards model (statsmodels PHReg, Breslow ties)."""
    from statsmodels.duration.hazard_regression import PHReg

    res = PHReg(np.asarray(times, dtype=float), np.asarray(X, dtype=float), status=np.asarray(events)).fit()
    params = np.asarray(res.params, dtype=float)
    bse = np.asarray(res.bse, dtype=float)
    pvalues = np.asarray(res.pvalues, dtype=float)
    out = Cox(
        terms=list(X.columns),
        coef=[float(v) for v in params],
        se=[float(v) for v in bse],
        p=[float(v) for v in pvalues],
    )
    # global Wald test: b' V^-1 b on len(terms) degrees of freedom (PHReg exposes no likelihood-ratio test)
    cov = np.asarray(res.cov_params(), dtype=float)
    out.chi2 = float(params @ np.linalg.pinv(cov) @ params)
    out.chi2_p = float(sps.chi2.sf(out.chi2, len(out.terms)))
    # proportional hazards: Pearson r between each covariate's Schoenfeld residual and the rank of the
    # event times (the quantity the exact Grambsch–Therneau test / R's cox.zph is built on)
    try:
        r = np.asarray(res.schoenfeld_residuals, dtype=float)
        event_rows = np.asarray(events) == 1
        r = r[event_rows]
        rank = sps.rankdata(np.asarray(times, dtype=float)[event_rows])
        out.ph_r = [
            float(np.corrcoef(rank, r[:, j])[0, 1]) if r[:, j].std() > 0 else 0.0 for j in range(r.shape[1])
        ]
    except (AttributeError, ValueError):
        out.ph_r = [0.0] * len(out.terms)
    return out
