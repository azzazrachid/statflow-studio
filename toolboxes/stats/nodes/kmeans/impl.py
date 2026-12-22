"""stats.kmeans — k-means on standardised or raw variables, k suggested by silhouette, profiles, plot."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import item_frame
from statflow_core.stats.palette import OKABE_ITO, SCHEMA
from statflow_core.stats.report import Check, Table

MAX_SUGGEST = 10


def _fit(X: np.ndarray, k: int, n_init: int, max_iter: int, seed: int) -> Any:
    from sklearn.cluster import KMeans

    return KMeans(n_clusters=k, n_init=n_init, max_iter=max_iter, random_state=seed).fit(X)


def _silhouette(X: np.ndarray, labels: np.ndarray) -> float:
    from sklearn.metrics import silhouette_score

    return float(silhouette_score(X, labels)) if len(set(labels)) > 1 else 0.0


def _ordered(model: Any) -> np.ndarray:
    """Cluster labels renumbered by decreasing size (ties: by the first standardised coordinate)."""
    sizes = np.bincount(model.labels_)
    centers = model.cluster_centers_
    order = sorted(range(len(sizes)), key=lambda c: (-sizes[c], float(centers[c, 0])))
    rank = {old: new for new, old in enumerate(order)}
    return np.array([rank[c] for c in model.labels_])


def scatter(X: np.ndarray, labels: np.ndarray, columns: list[str]) -> dict[str, Any]:
    rows = [{"x": float(X[i, 0]), "y": float(X[i, 1]), "cluster": f"{labels[i] + 1}"} for i in range(len(X))]
    colors = [OKABE_ITO[i % len(OKABE_ITO)] for i in range(int(labels.max()) + 1)]
    return {
        "$schema": SCHEMA,
        "title": f"Clusters on {columns[0]} and {columns[1]}"
        + ("" if len(columns) == 2 else f" (the first two of {len(columns)} variables)"),
        "width": "container",
        "height": 280,
        "data": {"values": rows},
        "mark": {"type": "point", "filled": True, "size": 70},
        "encoding": {
            "x": {"field": "x", "type": "quantitative", "title": columns[0]},
            "y": {"field": "y", "type": "quantitative", "title": columns[1]},
            "color": {
                "field": "cluster",
                "type": "nominal",
                "title": "Cluster",
                "scale": {"range": colors},
            },
        },
    }


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    variables = list(params["variables"] or [])
    X = item_frame(df, variables, ctx, minimum=2)
    n, p = X.shape
    standardize = bool(params["standardize"])
    Z = ((X - X.mean()) / X.std(ddof=1)) if standardize else X
    A = Z.to_numpy(float)
    k = int(params["k"] or 0)
    n_init, max_iter, seed = int(params["n_init"]), int(params["max_iter"]), int(params["seed"])
    if k < 0 or k > min(20, n):
        raise NodeError(
            f"{k} clusters is impossible for {n} cases.",
            why="Each cluster needs cases, and there are more clusters than cases or the limit of 20.",
            fix=f"Choose between 2 and {min(20, n)}.",
            code="too_many_clusters",
        )
    scores: dict[int, float] = {}
    suggested: int | None = None
    if k == 0 or k == 1:
        for c in range(2, min(MAX_SUGGEST, n - 1) + 1):
            scores[c] = _silhouette(A, _fit(A, c, n_init, max_iter, seed).labels_)
        suggested = max(scores, key=lambda c: scores[c]) if scores else 1
        if k == 0:
            k = suggested
    model = _fit(A, k, n_init, max_iter, seed)
    labels = _ordered(model)
    sil = _silhouette(A, labels)
    sizes = np.bincount(labels)
    if (sizes == 0).any():
        ctx.warn("An empty cluster appeared; its profile is missing.")
    # centroids back on the original scale, in the same (size-ordered) order
    centers_std = np.vstack([A[labels == c].mean(axis=0) for c in range(k)])
    centers = centers_std * X.std(ddof=1).to_numpy() + X.mean().to_numpy() if standardize else centers_std
    inertia = float(((A - centers_std[labels]) ** 2).sum())
    total_ss = float(((A - A.mean(axis=0)) ** 2).sum())
    largest = int(sizes.max())
    profiles = [
        {
            "cluster": f"{c + 1}",
            "n": int(sizes[c]),
            **{v: float(centers[c, j]) for j, v in enumerate(variables)},
        }
        for c in range(k)
    ]
    # the highest average of the largest cluster, named for the answer
    j_top = int(np.abs(centers[0]).argmax()) if k else 0
    top = f"{variables[j_top]} ({centers[0, j_top]:.2f})" if k and largest else ""
    values: dict[str, Any] = {
        "n": n,
        "p": p,
        "k": k,
        "sil": sil,
        "inertia": inertia,
        "largest": largest,
        "largest_pct": float(100 * largest / n),
        "explained_pct": float(100 * (1 - inertia / total_ss)) if total_ss else 0.0,
    }
    for c in range(k):
        values[f"size.{c + 1}"] = int(sizes[c])
        for j, v in enumerate(variables):
            values[f"centroid.{v}.{c + 1}"] = float(centers[c, j])
    for c, s in scores.items():
        values[f"silhouette.{c}"] = float(s)

    checks = [
        Check(
            "numeric_variables",
            "Numeric variables",
            "green",
            f"{p} numeric variables; rows with a missing value were left out.",
        ),
        Check(
            "enough_cases",
            "Enough cases per cluster",
            "green" if n >= 10 * k else "amber" if n >= 5 * k else "red",
            f"{n} cases for {k} clusters ({n / max(k, 1):.1f} per cluster; a guideline is 10).",
            "Fewer clusters would be more stable." if n < 10 * k else "",
        ),
        Check(
            "cluster_structure",
            "Clear cluster structure (silhouette)",
            "green" if sil >= 0.5 else "amber" if sil >= 0.25 else "red",
            f"Silhouette = {sil:.2f} (above .50 clear, .25–.50 weak, below .25 no real structure).",
            "The cases may not form distinct groups: try another k or other variables." if sil < 0.25 else "",
        ),
        Check(
            "standardized",
            "Variables on the same footing",
            "green" if standardize else "amber",
            "Variables are standardised."
            if standardize
            else "Raw units: variables with a larger spread dominate the distances.",
            "" if standardize else "Turn Standardise on unless the units are meant to weigh.",
        ),
    ]
    tables = [
        Table(
            "Cluster profiles (averages on the original scale)",
            [("cluster", "Cluster", "text"), ("n", "n", "int")] + [(v, v, "num2") for v in variables],
            profiles,
            note="Clusters are numbered by decreasing size.",
        )
    ]
    if scores:
        tables.append(
            Table(
                "Choosing k (silhouette)",
                [("k", "Clusters", "int"), ("silhouette", "Silhouette", "num2")],
                [{"k": c, "silhouette": s} for c, s in scores.items()],
                note=f"Best k: {suggested}.",
            )
        )
    report = ctx.report(
        title=f"K-means clustering: {k} clusters",
        method=f"K-means ({k} clusters, {'standardised' if standardize else 'raw'} variables)",
        values=values,
        template_values={
            "largest": largest,
            "top": top,
            "suggested": suggested,
            "init": "k-means++",
            "standardize": standardize,
            "n_init": n_init,
            "seed": seed,
        },
        tables=tables,
        checks=checks,
        charts=[scatter(A, labels, variables)],
    )
    data = X.reset_index(drop=True)
    data["cluster"] = labels + 1
    chart = scatter(A, labels, variables)
    return {"report": report, "table": pd.DataFrame(profiles), "data": data, "chart": chart}
