"""stats.correlation — Pearson (Fisher-z CI), Spearman (t approx.) or Kendall τ-b (normal approx.)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.apa import bounded, significant
from statflow_core.stats.columns import numeric
from statflow_core.stats.effects import direction, r_magnitude
from statflow_core.stats.nonparametric import kendall_tau_b
from statflow_core.stats.report import Table

NAMES = {"pearson": "Pearson", "spearman": "Spearman", "kendall": "Kendall"}
SYMBOL = {"pearson": "r", "spearman": "r_s", "kendall": "τ_b"}


def correlate(x: np.ndarray, y: np.ndarray, method: str, conf: float) -> dict[str, Any]:
    n = len(x)
    out: dict[str, Any] = {"n": n, "ci_low": None, "ci_high": None, "statistic": None, "df": None}
    if method == "pearson":
        res = stats.pearsonr(x, y)
        ci = res.confidence_interval(conf)
        r = float(res.statistic)
        out.update(
            r=r,
            p=float(res.pvalue),
            ci_low=float(ci.low),
            ci_high=float(ci.high),
            df=n - 2,
            statistic=r * math.sqrt((n - 2) / (1 - r**2)) if abs(r) < 1 else math.inf,
        )
    elif method == "spearman":
        res = stats.spearmanr(x, y)
        out.update(r=float(res.statistic), p=float(res.pvalue), df=n - 2)
    else:
        tau, z, p = kendall_tau_b(x, y)
        out.update(r=tau, p=p, statistic=z)
    return out


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    cols = list(params["columns"])
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise NodeError(
            f"Variable(s) not found: {', '.join(missing)}",
            why="They are not in the incoming data.",
            fix="Pick the variables again.",
            code="unknown_column",
        )
    if len(cols) < 2:
        raise NodeError(
            "Choose at least two variables.",
            why="A correlation relates two variables.",
            fix="Pick two or more numeric variables in the inspector.",
            code="missing_parameter",
        )
    method, conf = params["method"], params["confidence"]
    data = pd.DataFrame({c: numeric(df, c) for c in cols})
    pairs = []
    matrix = pd.DataFrame(np.eye(len(cols)), index=cols, columns=cols)
    values: dict[str, Any] = {}
    for i, a in enumerate(cols):
        for b in cols[i + 1 :]:
            sub = data[[a, b]].dropna()
            if len(sub) < 3:
                raise NodeError(
                    f"Fewer than 3 complete pairs for {a} and {b}.",
                    why="A correlation needs at least 3.",
                    fix="Check missing values.",
                    code="too_few_values",
                )
            if sub[a].nunique() < 2 or sub[b].nunique() < 2:
                raise NodeError(
                    f"'{a if sub[a].nunique() < 2 else b}' has the same value everywhere.",
                    why="A constant cannot correlate with anything.",
                    fix="Remove it from the variables.",
                    code="constant_variable",
                )
            res = correlate(sub[a].to_numpy(float), sub[b].to_numpy(float), method, conf)
            matrix.loc[a, b] = matrix.loc[b, a] = res["r"]
            pairs.append({"x": a, "y": b, **res})
            for k in ("r", "p", "n", "ci_low", "ci_high"):
                values[f"pairs.{a}~{b}.{k}"] = res[k]
    pair = len(pairs) == 1
    if pair:
        values.update({k: pairs[0][k] for k in ("r", "p", "n", "ci_low", "ci_high", "statistic", "df")})
        dropped = int(len(data) - pairs[0]["n"])
        if dropped:
            ctx.warn(f"{dropped} row(s) with a missing value were left out.")
    sig = [p for p in pairs if p["p"] < 0.05]
    strongest = max(pairs, key=lambda p: abs(p["r"]))
    first = pairs[0]
    mat = matrix.reset_index().rename(columns={"index": "variable"})
    report = ctx.report(
        title=f"{NAMES[method]} correlation: {', '.join(cols)}",
        method=f"{NAMES[method]} correlation",
        values=values,
        template_values={
            "pair": pair,
            "x": first["x"],
            "y": first["y"],
            "r": first["r"],
            "p": first["p"],
            "n": first["n"],
            "ci_low": first["ci_low"],
            "ci_high": first["ci_high"],
            "df": first["df"],
            "confidence": conf,
            "significant": significant(first["p"]),
            "magnitude": r_magnitude(first["r"]),
            "direction": direction(first["r"]),
            "symbol": SYMBOL[method],
            "method_name": NAMES[method],
            "n_sig": len(sig),
            "n_pairs": len(pairs),
            "strongest": f"{strongest['x']} and {strongest['y']} ({bounded(strongest['r'])})" if sig else "",
        },
        tables=[
            Table(
                "Correlation matrix",
                [("variable", "", "text")] + [(c, c, "bounded") for c in cols],
                mat.to_dict("records"),
            ),
            Table(
                "Pairs",
                [
                    ("x", "Variable 1", "text"),
                    ("y", "Variable 2", "text"),
                    ("r", SYMBOL[method], "bounded"),
                    ("p", "p", "p"),
                    ("n", "n", "int"),
                    ("ci_low", "CI low", "bounded"),
                    ("ci_high", "CI high", "bounded"),
                ],
                pairs,
            ),
        ],
    )
    return {"report": report, "table": mat}
