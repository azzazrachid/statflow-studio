"""Scale reliability and exploratory factor analysis (ADR 0017).

Written from the published definitions (no GPL code is used):

* Cronbach (1951) α; standardised α from the mean inter-item correlation; Feldt (1965) confidence interval.
* McDonald (1999) ω total from a one-factor model: (Σλ)² / ((Σλ)² + Σψ).
* Minimum-residual (ULS) factoring: uniquenesses ψ minimise Σ_{i≠j} (r_ij − (ΛΛ')_ij)², Λ from the leading
  eigenvectors of R − diag(ψ). Iterated principal axis factoring for comparison.
* Kaiser (1958) varimax, Hendrickson & White (1964) promax (power 4), and direct quartimin ("oblimin",
  γ = 0) by gradient projection (Jennrich 2002; Bernaards & Jennrich 2005).
* Kaiser–Meyer–Olkin measure of sampling adequacy; Bartlett (1950) sphericity test; Horn (1965) parallel
  analysis.

Factor order and signs follow one convention: factors are sorted by the sum of squared loadings (largest
first) and each factor is flipped so its loadings sum to a positive number.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import optimize, stats


# ----------------------------------------------------------------------------- reliability
@dataclass
class Alpha:
    alpha: float
    alpha_std: float
    mean_r: float
    ci_low: float
    ci_high: float
    item_total: list[float]  # corrected item–total correlation (item vs sum of the other items)
    alpha_if_deleted: list[float]
    n: int
    k: int


def cronbach_alpha(X: np.ndarray, confidence: float = 0.95) -> Alpha:
    n, k = X.shape
    C = np.cov(X, rowvar=False, ddof=1)
    total_var = C.sum()
    alpha = k / (k - 1) * (1 - np.trace(C) / total_var)
    R = np.corrcoef(X, rowvar=False)
    mean_r = (R.sum() - k) / (k * (k - 1))
    alpha_std = k * mean_r / (1 + (k - 1) * mean_r)
    df1, df2 = n - 1, (n - 1) * (k - 1)
    g = (1 - confidence) / 2
    ci_low = 1 - (1 - alpha) * stats.f.ppf(1 - g, df1, df2)
    ci_high = 1 - (1 - alpha) * stats.f.ppf(g, df1, df2)
    item_total, deleted = [], []
    for j in range(k):
        rest = np.delete(X, j, axis=1)
        item_total.append(float(np.corrcoef(X[:, j], rest.sum(axis=1))[0, 1]))
        if k > 2:
            Cr = np.delete(np.delete(C, j, 0), j, 1)
            deleted.append(float((k - 1) / (k - 2) * (1 - np.trace(Cr) / Cr.sum())))
        else:
            deleted.append(float("nan"))
    return Alpha(
        float(alpha),
        float(alpha_std),
        float(mean_r),
        float(ci_low),
        float(ci_high),
        item_total,
        deleted,
        n,
        k,
    )


def omega_total(R: np.ndarray) -> tuple[float, np.ndarray]:
    """McDonald's ω total from a one-factor minimum-residual solution on the correlation matrix."""
    fa = minres(R, 1)
    lam = fa.loadings[:, 0]
    if lam.sum() < 0:
        lam = -lam
    psi = 1 - lam**2
    return float(lam.sum() ** 2 / (lam.sum() ** 2 + psi.sum())), lam


# ----------------------------------------------------------------------------- extraction
@dataclass
class Extraction:
    loadings: np.ndarray  # p × m, unrotated
    communalities: np.ndarray
    converged: bool
    iterations: int


def smc(R: np.ndarray) -> np.ndarray:
    """Squared multiple correlation of each variable with all the others: 1 − 1 / diag(R⁻¹)."""
    try:
        return np.asarray(1 - 1 / np.diag(np.linalg.inv(R)))
    except np.linalg.LinAlgError:
        return np.asarray(1 - 1 / np.diag(np.linalg.pinv(R)))


def _loadings_from(R: np.ndarray, psi: np.ndarray, m: int) -> np.ndarray:
    S = R.copy()
    np.fill_diagonal(S, 1 - psi)
    values, vectors = np.linalg.eigh(S)
    idx = np.argsort(values)[::-1][:m]
    values = np.clip(values[idx], np.finfo(float).eps * 100, None)
    return np.asarray(vectors[:, idx] * np.sqrt(values))


def _off_diagonal_residual(psi: np.ndarray, R: np.ndarray, m: int) -> float:
    L = _loadings_from(R, psi, m)
    resid = R - L @ L.T
    np.fill_diagonal(resid, 0.0)
    return float((resid**2).sum())


def minres(R: np.ndarray, m: int) -> Extraction:
    p = R.shape[0]
    start = np.clip(1 - smc(R), 0.005, 1.0)
    res = optimize.minimize(
        _off_diagonal_residual,
        start,
        args=(R, m),
        method="L-BFGS-B",
        bounds=[(0.005, 1.0)] * p,
        options={"ftol": 1e-14, "gtol": 1e-10, "maxiter": 5000},
    )
    L = _loadings_from(R, res.x, m)
    return Extraction(L, (L**2).sum(axis=1), bool(res.success), int(res.nit))


def principal_axis(R: np.ndarray, m: int, max_iter: int = 1000, tol: float = 1e-9) -> Extraction:
    h2 = smc(R)
    L = _loadings_from(R, 1 - h2, m)
    for it in range(1, max_iter + 1):
        L = _loadings_from(R, 1 - h2, m)
        new = (L**2).sum(axis=1)
        if np.max(np.abs(new - h2)) < tol:
            return Extraction(L, new, True, it)
        h2 = new
    return Extraction(L, (L**2).sum(axis=1), False, max_iter)


# ----------------------------------------------------------------------------- rotation
@dataclass
class Rotation:
    loadings: np.ndarray  # pattern matrix for oblique rotations
    phi: np.ndarray | None = None  # factor correlations (oblique only)
    converged: bool = True
    structure: np.ndarray | None = None


def varimax(
    L: np.ndarray, normalize: bool = True, eps: float = 1e-10, max_iter: int = 1000
) -> tuple[np.ndarray, np.ndarray]:
    """Kaiser's varimax by the SVD algorithm; returns (rotated loadings, rotation matrix)."""
    p, m = L.shape
    if m < 2:
        return L.copy(), np.eye(m)
    h = np.sqrt((L**2).sum(axis=1)) if normalize else np.ones(p)
    A = L / h[:, None]
    T = np.eye(m)
    d_old = 0.0
    for _ in range(max_iter):
        Z = A @ T
        B = A.T @ (Z**3 - Z @ np.diag((Z**2).sum(axis=0)) / p)
        u, s, vt = np.linalg.svd(B)
        T = u @ vt
        d = s.sum()
        if d < d_old * (1 + eps):
            break
        d_old = d
    return (A @ T) * h[:, None], T


def promax(L: np.ndarray, power: int = 4) -> Rotation:
    V, Tv = varimax(L)
    Q = V * np.abs(V) ** (power - 1)
    U = np.linalg.lstsq(V, Q, rcond=None)[0]
    d = np.diag(np.linalg.inv(U.T @ U))
    U = U @ np.diag(np.sqrt(d))
    pattern = V @ U
    T = Tv @ U  # pattern = L @ T
    Ti = np.linalg.inv(T)
    phi = Ti @ Ti.T
    return Rotation(pattern, phi, True, pattern @ phi)


def _quartimin(L: np.ndarray) -> tuple[float, np.ndarray]:
    L2 = L**2
    N = np.ones((L.shape[1], L.shape[1])) - np.eye(L.shape[1])
    return float((L2 * (L2 @ N)).sum() / 4), L * (L2 @ N)


def oblimin(A: np.ndarray, eps: float = 1e-9, max_iter: int = 5000) -> Rotation:
    """Direct quartimin by oblique gradient projection: pattern = A (T')⁻¹ with unit-length columns of T."""
    m = A.shape[1]
    if m < 2:
        return Rotation(A.copy(), np.eye(1), True, A.copy())
    T = np.eye(m)
    L = A @ np.linalg.inv(T).T
    f, Gq = _quartimin(L)
    G = -(L.T @ Gq @ np.linalg.inv(T)).T
    step = 1.0
    converged = False
    for _ in range(max_iter):
        Gp = G - T @ np.diag((T * G).sum(axis=0))
        s = np.linalg.norm(Gp)
        if s < eps:
            converged = True
            break
        step *= 2
        for _ in range(20):
            X = T - step * Gp
            Tt = X / np.sqrt((X**2).sum(axis=0))
            Lt = A @ np.linalg.inv(Tt).T
            ft, Gqt = _quartimin(Lt)
            if ft < f - 0.5 * s**2 * step:
                break
            step /= 2
        T, L, f, Gq = Tt, Lt, ft, Gqt
        G = -(L.T @ Gq @ np.linalg.inv(T)).T
    phi = T.T @ T
    return Rotation(L, phi, converged, L @ phi)


def rotate(L: np.ndarray, method: str) -> Rotation:
    if L.shape[1] < 2 or method == "none":
        return Rotation(L.copy())
    if method == "varimax":
        return Rotation(varimax(L)[0])
    if method == "promax":
        return promax(L)
    if method == "oblimin":
        return oblimin(L)
    raise ValueError(f"Unknown rotation '{method}'")


def organise(rot: Rotation) -> Rotation:
    """Sort factors by sum of squared loadings and make each factor's loadings sum to a positive value."""
    L = rot.loadings
    ss = (L**2).sum(axis=0) if rot.phi is None else np.diag(L.T @ (L @ rot.phi))
    order = np.argsort(-ss, kind="stable")
    signs = np.sign(L[:, order].sum(axis=0))
    signs[signs == 0] = 1
    L2 = L[:, order] * signs
    phi = None if rot.phi is None else rot.phi[np.ix_(order, order)] * np.outer(signs, signs)
    return Rotation(L2, phi, rot.converged, None if phi is None else L2 @ phi)


# ----------------------------------------------------------------------------- adequacy and retention
@dataclass
class Adequacy:
    kmo: float
    msa: list[float]
    bartlett_chi2: float
    bartlett_df: int
    bartlett_p: float


def adequacy(R: np.ndarray, n: int) -> Adequacy:
    p = R.shape[0]
    Ri = np.linalg.pinv(R)
    d = np.sqrt(np.outer(np.diag(Ri), np.diag(Ri)))
    P = -Ri / d
    off = ~np.eye(p, dtype=bool)
    r2 = np.where(off, R**2, 0.0)
    p2 = np.where(off, P**2, 0.0)
    kmo = r2.sum() / (r2.sum() + p2.sum())
    msa = r2.sum(axis=0) / (r2.sum(axis=0) + p2.sum(axis=0))
    sign, logdet = np.linalg.slogdet(R)
    chi2 = -(n - 1 - (2 * p + 5) / 6) * logdet if sign > 0 else float("inf")
    df = p * (p - 1) // 2
    return Adequacy(float(kmo), [float(v) for v in msa], float(chi2), df, float(stats.chi2.sf(chi2, df)))


@dataclass
class Parallel:
    observed: list[float]
    simulated: list[float]  # 95th percentile of eigenvalues of random normal data
    suggested: int
    iterations: int = 100
    seed: int = 2027
    kaiser: int = field(default=0)


def parallel_analysis(R: np.ndarray, n: int, iterations: int = 100, seed: int = 2027) -> Parallel:
    """Horn's parallel analysis on the eigenvalues of the correlation matrix (95th percentile criterion)."""
    p = R.shape[0]
    observed = np.sort(np.linalg.eigvalsh(R))[::-1]
    rng = np.random.default_rng(seed)
    sims = np.empty((iterations, p))
    for i in range(iterations):
        Z = rng.standard_normal((n, p))
        sims[i] = np.sort(np.linalg.eigvalsh(np.corrcoef(Z, rowvar=False)))[::-1]
    threshold = np.percentile(sims, 95, axis=0)
    suggested = 0
    for o, t in zip(observed, threshold, strict=True):
        if o > t:
            suggested += 1
        else:
            break
    return Parallel(
        [float(v) for v in observed],
        [float(v) for v in threshold],
        suggested,
        iterations,
        seed,
        int((observed > 1).sum()),
    )
