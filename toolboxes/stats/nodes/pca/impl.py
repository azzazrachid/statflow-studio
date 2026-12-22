"""stats.pca — principal component analysis of a correlation or covariance matrix, Kaiser rule, scree."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats import psychometrics as P
from statflow_core.stats.columns import item_frame
from statflow_core.stats.palette import ACCENT, SCHEMA
from statflow_core.stats.report import Check, Table


def orient(vectors: np.ndarray) -> np.ndarray:
    """Flip each component so its largest absolute loading is positive (a readable, stable sign)."""
    out = vectors.copy()
    for j in range(out.shape[1]):
        col = out[:, j]
        if col[np.abs(col).argmax()] < 0:
            out[:, j] = -col
    return out


def scree(eigenvalues: np.ndarray, m: int) -> dict[str, Any]:
    rows = [{"component": i + 1, "eigenvalue": float(v)} for i, v in enumerate(eigenvalues)]
    return {
        "$schema": SCHEMA,
        "title": f"Scree plot — {m} component{'s' if m != 1 else ''} kept",
        "width": "container",
        "height": 240,
        "data": {"values": rows},
        "mark": {"type": "line", "point": True},
        "encoding": {
            "x": {"field": "component", "type": "ordinal", "title": "Component"},
            "y": {"field": "eigenvalue", "type": "quantitative", "title": "Eigenvalue"},
            "color": {"value": ACCENT},
        },
    }


def p_text(p: float) -> str:
    return "< .001" if p < 0.001 else f"= {p:.3f}".replace("0.", ".")


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    variables = list(params["variables"] or [])
    X = item_frame(df, variables, ctx, minimum=2)
    n, k = X.shape
    if n <= k:
        raise NodeError(
            f"Only {n} complete rows for {k} variables.",
            why="Components cannot be identified with as many variables as rows.",
            fix="Use fewer variables or collect more data.",
            code="too_few_values",
        )
    standardize = bool(params["standardize"])
    if standardize:
        # sample SD (n - 1), as R's scale() and prcomp(scale. = TRUE)
        Z = (X - X.mean()) / X.std(ddof=1)
        cov = np.corrcoef(Z.to_numpy(float), rowvar=False)
    else:
        Z = X - X.mean()
        cov = np.cov(Z.to_numpy(float), rowvar=False)
    eigval, eigvec = np.linalg.eigh(cov)
    order = np.argsort(eigval)[::-1]
    eigval = np.clip(eigval[order], 0, None)
    eigvec = orient(eigvec[:, order])
    kaiser = int((eigval > 1).sum()) if standardize else int((eigval > eigval.mean()).sum())
    max_m = min(k, n - 1)
    requested = int(params["n_components"] or 0)
    if requested:
        m, how = min(requested, max_m), "user"
    else:
        m, how = max(1, min(kaiser or 1, max_m)), "kaiser"
    ev = eigval[:m]
    loadings = eigvec[:, :m] * np.sqrt(ev)
    scores = Z.to_numpy(float) @ eigvec[:, :m]
    h2 = (loadings**2).sum(axis=1)
    total = eigval.sum()
    pct = 100 * ev / total
    cum = float(pct.sum())
    ad = P.adequacy(cov, n)
    cutoff = float(params["cutoff"])
    comps = [f"PC{j + 1}" for j in range(m)]
    main = [
        f"{variables[i]} {f'{loadings[i, j]:.2f}'.replace('0.', '.')}"
        for j in range(m)
        for i in [int(np.abs(loadings[:, j]).argmax())]
    ]

    values: dict[str, Any] = {
        "n": n,
        "k": k,
        "m": m,
        "kaiser": kaiser,
        "cum_pct": cum,
        "kmo": ad.kmo,
        "bartlett_chi2": ad.bartlett_chi2,
        "bartlett_df": ad.bartlett_df,
        "bartlett_p": ad.bartlett_p,
    }
    for i, v in enumerate(eigval, 1):
        values[f"eigen.{i}"] = float(v)
    for j in range(m):
        values[f"pct.{comps[j]}"] = float(pct[j])
        values[f"cum.{comps[j]}"] = float(100 * ev[: j + 1].sum() / total)
    for i, var in enumerate(variables):
        values[f"h2.{var}"] = float(h2[i])
        for j, c in enumerate(comps):
            values[f"loadings.{var}.{c}"] = float(loadings[i, j])

    display = []
    for i, var in enumerate(variables):
        row: dict[str, Any] = {"variable": var}
        for j, c in enumerate(comps):
            row[c] = float(loadings[i, j]) if abs(loadings[i, j]) >= cutoff else None
        row["h2"] = float(h2[i])
        display.append(row)
    low_h2 = [variables[i] for i in range(k) if h2[i] < 0.5]
    checks = [
        Check(
            "sample_size_pca",
            "Enough rows",
            "green" if n >= max(50, 5 * k) else "amber" if n >= 20 else "red",
            f"{n} complete rows for {k} variables (guideline: at least {max(50, 5 * k)}).",
        ),
        Check(
            "kmo",
            "Sampling adequacy (KMO)",
            "green" if ad.kmo >= 0.7 else "amber" if ad.kmo >= 0.5 else "red",
            f"KMO = {ad.kmo:.2f}.",
            "" if ad.kmo >= 0.5 else "The variables share too little; components would not be stable.",
        ),
        Check(
            "bartlett_sphericity",
            "Variables correlate (Bartlett)",
            "green" if ad.bartlett_p < 0.05 else "red",
            f"χ²({ad.bartlett_df}) = {ad.bartlett_chi2:.2f}, p {p_text(ad.bartlett_p)}.",
        ),
        Check(
            "communalities",
            "Variables well represented",
            "amber" if low_h2 else "green",
            f"Communality below .50 for: {', '.join(low_h2)}."
            if low_h2
            else "Every variable's communality is .50 or more.",
            "Consider dropping these variables or keeping more components." if low_h2 else "",
        ),
    ]
    tables = [
        Table(
            f"Loadings ({'correlation' if standardize else 'covariance'} matrix)",
            [("variable", "Variable", "text")]
            + [(c, c, "bounded") for c in comps]
            + [("h2", "h²", "bounded")],
            display,
            note=f"Loadings below {cutoff:.2f} are hidden. h² = communality.",
        ),
        Table(
            "Variance explained",
            [
                ("component", "Component", "text"),
                ("eigenvalue", "Eigenvalue", "num2"),
                ("pct", "% of variance", "num2"),
                ("cumulative", "Cumulative %", "num2"),
            ],
            [
                {
                    "component": c,
                    "eigenvalue": float(ev[j]),
                    "pct": float(pct[j]),
                    "cumulative": float(100 * ev[: j + 1].sum() / total),
                }
                for j, c in enumerate(comps)
            ],
            note=f"Kaiser's rule keeps eigenvalues above 1: {kaiser} component{'s' if kaiser != 1 else ''}.",
        ),
    ]
    scores_df = pd.DataFrame(scores, columns=comps, index=X.index)  # keeps the input row labels
    report = ctx.report(
        title=f"Principal component analysis: {k} variables",
        method="Principal component analysis on the "
        + ("correlation" if standardize else "covariance")
        + " matrix",
        values=values,
        template_values={
            "m": m,
            "how": how,
            "k": k,
            "n": n,
            "standardize": standardize,
            "cutoff": cutoff,
            "main": main[0] if main else "",
            "first_pct": float(pct[0]),
            "last_pct": float(pct[-1]),
            "eigenvalues": [f"{v:.3f}" for v in eigval],
        },
        tables=tables,
        checks=checks,
        charts=[scree(eigval, m)],
    )
    loadings_df = pd.DataFrame(loadings, index=X.columns, columns=comps).reset_index(names="variable")
    return {"report": report, "table": loadings_df, "scores": scores_df, "chart": scree(eigval, m)}
