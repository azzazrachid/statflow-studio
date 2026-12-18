"""survey.efa — KMO, Bartlett, parallel analysis, minres / principal-axis extraction, rotation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats import psychometrics as P
from statflow_core.stats.columns import item_frame
from statflow_core.stats.palette import ACCENT, OKABE_ITO, SCHEMA
from statflow_core.stats.report import Check, Table

METHODS = {"minres": "minimum residual", "pa": "principal axis"}
ROTATIONS = {"oblimin": "oblimin", "promax": "promax", "varimax": "varimax", "none": "no"}


def p_text(p: float) -> str:
    return "< .001" if p < 0.001 else f"= {p:.3f}".replace("0.", ".")


def kmo_word(k: float) -> str:
    return (
        "excellent"
        if k >= 0.9
        else "good"
        if k >= 0.8
        else "adequate"
        if k >= 0.7
        else "mediocre"
        if k >= 0.6
        else "poor"
        if k >= 0.5
        else "unacceptable"
    )


def scree(par: P.Parallel, m: int) -> dict[str, Any]:
    rows = [{"factor": i + 1, "eigenvalue": v, "series": "Your data"} for i, v in enumerate(par.observed)]
    rows += [
        {"factor": i + 1, "eigenvalue": v, "series": "Random data (95th percentile)"}
        for i, v in enumerate(par.simulated)
    ]
    return {
        "$schema": SCHEMA,
        "title": f"Scree plot — {m} factor{'s' if m != 1 else ''} kept",
        "width": "container",
        "height": 240,
        "data": {"values": rows},
        "mark": {"type": "line", "point": True},
        "encoding": {
            "x": {"field": "factor", "type": "ordinal", "title": "Factor"},
            "y": {"field": "eigenvalue", "type": "quantitative", "title": "Eigenvalue"},
            "color": {
                "field": "series",
                "type": "nominal",
                "title": None,
                "scale": {"range": [ACCENT, OKABE_ITO[1]]},
                "legend": {"orient": "top"},
            },
            "strokeDash": {"field": "series", "type": "nominal", "legend": None},
        },
    }


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    items = list(params["items"] or [])
    X = item_frame(df, items, ctx, minimum=3)
    n, k = X.shape
    if n <= k:
        raise NodeError(
            f"Only {n} complete respondents for {k} items.",
            why="Factor analysis needs clearly more respondents than items.",
            fix="Use fewer items or collect more answers.",
            code="too_few_values",
        )
    R = np.corrcoef(X.to_numpy(float), rowvar=False)
    ad = P.adequacy(R, n)
    par = P.parallel_analysis(R, n, seed=int(params["seed"]))
    max_m = max(1, (k - 1) // 2)
    requested = int(params["n_factors"] or 0)
    if requested:
        m = requested
        how = "number chosen by you"
        if m > max_m:
            raise NodeError(
                f"{m} factors is too many for {k} items.",
                why="Each factor needs at least about three items.",
                fix=f"Choose at most {max_m} factor(s).",
                code="too_many_factors",
            )
    else:
        m = min(max(par.suggested, 1), max_m)
        how = "suggested by parallel analysis"
    extraction = P.minres(R, m) if params["method"] == "minres" else P.principal_axis(R, m)
    rot = P.organise(P.rotate(extraction.loadings, params["rotation"]))
    L = rot.loadings
    h2 = extraction.communalities
    factors = [f"F{j + 1}" for j in range(m)]
    ss = np.diag(L.T @ L @ rot.phi) if rot.phi is not None else (L**2).sum(axis=0)
    cutoff = float(params["cutoff"])

    values: dict[str, Any] = {
        "kmo": ad.kmo,
        "bartlett_chi2": ad.bartlett_chi2,
        "bartlett_df": ad.bartlett_df,
        "bartlett_p": ad.bartlett_p,
        "n": n,
        "k": k,
        "n_factors": m,
        "suggested": par.suggested,
        "kaiser": par.kaiser,
        "variance_pct": float(100 * ss.sum() / k),
    }
    for i, v in enumerate(par.observed, 1):
        values[f"eigen.{i}"] = v
    for j, f in enumerate(factors):
        values[f"ss.{f}"] = float(ss[j])
    for i, item in enumerate(items):
        values[f"h2.{item}"] = float(h2[i])
        values[f"msa.{item}"] = ad.msa[i]
        for j, f in enumerate(factors):
            values[f"loadings.{item}.{f}"] = float(L[i, j])
    if rot.phi is not None:
        for a in range(m):
            for b in range(a + 1, m):
                values[f"phi.{factors[a]}~{factors[b]}"] = float(rot.phi[a, b])

    # items sorted by their main factor, then by loading size (the usual way to read a loading table)
    main = np.abs(L).argmax(axis=1)
    order = sorted(range(k), key=lambda i: (main[i], -abs(L[i, main[i]])))
    display, full = [], []
    for i in order:
        row: dict[str, Any] = {"item": items[i]}
        full_row: dict[str, Any] = {"item": items[i]}
        for j, f in enumerate(factors):
            full_row[f] = float(L[i, j])
            row[f] = float(L[i, j]) if abs(L[i, j]) >= cutoff else None
        row["h2"] = full_row["h2"] = float(h2[i])
        display.append(row)
        full.append(full_row)
    groups = []
    for j, f in enumerate(factors):
        members = [items[i] for i in order if main[i] == j and abs(L[i, j]) >= cutoff]
        if members:
            groups.append(f"{f} ({', '.join(members)})")
    unclear = [items[i] for i in range(k) if np.abs(L[i]).max() < cutoff]
    cross = [items[i] for i in range(k) if (np.abs(L[i]) >= cutoff).sum() > 1]
    heywood = [items[i] for i in range(k) if h2[i] >= 0.999]
    phi_text = ""
    if rot.phi is not None and m > 1:
        pairs = [
            f"{factors[a]}–{factors[b]} r = {rot.phi[a, b]:.2f}".replace("0.", ".")
            for a in range(m)
            for b in range(a + 1, m)
        ]
        phi_text = "Factor correlations: " + ", ".join(pairs) + "."

    need = max(100, 5 * k)
    checks = [
        Check(
            "sample_size_efa",
            "Enough respondents",
            "green" if n >= need else "amber" if n >= 50 else "red",
            f"{n} complete respondents for {k} items (guideline: at least {need}).",
        ),
        Check(
            "kmo",
            "Sampling adequacy (KMO)",
            "green" if ad.kmo >= 0.7 else "amber" if ad.kmo >= 0.5 else "red",
            f"KMO = {ad.kmo:.2f} ({kmo_word(ad.kmo)}). Items with low adequacy: "
            + (", ".join(f"{items[i]} ({ad.msa[i]:.2f})" for i in range(k) if ad.msa[i] < 0.5) or "none")
            + ".",
            "" if ad.kmo >= 0.5 else "The items share too little; factor analysis is not appropriate.",
        ),
        Check(
            "bartlett_sphericity",
            "Items correlate (Bartlett)",
            "green" if ad.bartlett_p < 0.05 else "red",
            f"χ²({ad.bartlett_df}) = {ad.bartlett_chi2:.2f}, p {p_text(ad.bartlett_p)}.",
        ),
        Check(
            "clear_loadings",
            "Every item has a clear factor",
            "amber" if unclear else "green",
            f"No loading ≥ {cutoff:.2f}: {', '.join(unclear)}."
            if unclear
            else "Every item loads clearly on a factor.",
            "Consider removing these items or changing the number of factors." if unclear else "",
        ),
        Check(
            "solution",
            "Proper solution",
            "red" if heywood or not extraction.converged else "green",
            (f"Communality of 1 or more (Heywood case): {', '.join(heywood)}." if heywood else "")
            + ("" if extraction.converged else " The extraction did not converge.")
            or "Communalities are below 1 and the extraction converged.",
            "Use fewer factors or remove the item." if heywood else "",
        ),
    ]
    tables = [
        Table(
            f"Loadings ({ROTATIONS[params['rotation']]} rotation)",
            [("item", "Item", "text")] + [(f, f, "bounded") for f in factors] + [("h2", "h²", "bounded")],
            display,
            note=f"Loadings below {cutoff:.2f} are hidden. h² = communality."
            + (" Pattern loadings (oblique rotation)." if rot.phi is not None else ""),
        ),
        Table(
            "Variance explained",
            [
                ("factor", "Factor", "text"),
                ("ss", "Sum of squared loadings", "num2"),
                ("pct", "% of variance", "num2"),
            ],
            [{"factor": f, "ss": float(ss[j]), "pct": float(100 * ss[j] / k)} for j, f in enumerate(factors)],
        ),
        Table(
            "Number of factors",
            [
                ("factor", "Factor", "int"),
                ("observed", "Eigenvalue", "num2"),
                ("random", "Random data (95th pct.)", "num2"),
            ],
            [
                {"factor": i + 1, "observed": o, "random": s}
                for i, (o, s) in enumerate(zip(par.observed, par.simulated, strict=True))
            ],
            note=f"Parallel analysis suggests {par.suggested}; eigenvalues above 1 (Kaiser): {par.kaiser}.",
        ),
    ]
    if rot.phi is not None and m > 1:
        tables.append(
            Table(
                "Factor correlations",
                [("factor", "", "text")] + [(f, f, "bounded") for f in factors],
                [
                    {"factor": factors[a], **{factors[b]: float(rot.phi[a, b]) for b in range(m)}}
                    for a in range(m)
                ],
            )
        )
    report = ctx.report(
        title=f"Factor analysis: {k} items",
        method=(
            f"Exploratory factor analysis ({METHODS[params['method']]}, "
            f"{ROTATIONS[params['rotation']]} rotation)"
        ),
        values=values,
        template_values={
            "m": m,
            "groups": "; ".join(groups),
            "how": how,
            "kmo_word": kmo_word(ad.kmo),
            "cutoff": cutoff,
            "unclear": ", ".join(unclear),
            "cross": ", ".join(cross),
            "phi_text": phi_text,
            "method_name": METHODS[params["method"]],
            "rotation_name": ROTATIONS[params["rotation"]],
            "iterations": par.iterations,
            "items": items,
        },
        tables=tables,
        checks=checks,
        charts=[scree(par, m)],
    )
    return {"report": report, "table": pd.DataFrame(full)}
