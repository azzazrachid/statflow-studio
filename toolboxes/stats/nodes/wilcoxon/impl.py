"""stats.wilcoxon — Wilcoxon signed-rank test on first − second (R's V statistic)."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats

from statflow_core.nodes.types import NodeContext
from statflow_core.stats.apa import significant
from statflow_core.stats.columns import paired_samples
from statflow_core.stats.effects import r_magnitude
from statflow_core.stats.nonparametric import wilcoxon_signed_rank
from statflow_core.stats.report import Table


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    a, xa, b, xb = paired_samples(inputs["table"], params, ctx)
    d = xa - xb
    res = wilcoxon_signed_rank(d, params["alternative"], params["method"], params["continuity"])
    nz = d[d != 0]
    total = float(stats.rankdata(np.abs(nz)).sum()) if len(nz) else 0.0
    rrb = (2 * res.statistic - total) / total if total else 0.0
    if res.method != "exact" and params["method"] == "auto":
        ctx.warn("There are ties or zero differences, so the p-value uses the normal approximation.")
    values = {
        "statistic": res.statistic,
        "p": res.p,
        "z": res.z,
        "n": len(d),
        "n_used": len(nz),
        "n_pos": int(np.sum(d > 0)),
        "n_neg": int(np.sum(d < 0)),
        "n_zero": int(np.sum(d == 0)),
        "median_diff": float(np.median(d)),
        "rank_biserial": rrb,
    }
    report = ctx.report(
        title=f"{a} vs {b} (paired, ranks)",
        method="Wilcoxon signed-rank test",
        values=values,
        template_values={
            "a": a,
            "b": b,
            "significant": significant(res.p),
            "magnitude": r_magnitude(rrb),
            "method_used": res.method,
        },
        tables=[
            Table(
                "Wilcoxon signed-rank test",
                [
                    ("n", "Pairs", "int"),
                    ("n_zero", "No change", "int"),
                    ("median_diff", "Mdn difference", "num2"),
                    ("statistic", "V", "num2"),
                    ("z", "z", "num2"),
                    ("p", "p", "p"),
                    ("rank_biserial", "r_rb", "bounded"),
                ],
                [values],
            )
        ],
    )
    return {"report": report}
