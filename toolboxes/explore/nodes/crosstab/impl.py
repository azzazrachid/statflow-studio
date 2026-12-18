"""explore.crosstab — two-way counts with row, column or total percentages."""

from __future__ import annotations

from typing import Any

import pandas as pd

from statflow_core.nodes.types import NodeContext
from statflow_core.stats.columns import require
from statflow_core.stats.contingency import contingency
from statflow_core.stats.report import Table

PCT_TEXT = {"row": "within each row", "column": "within each column", "total": "of the total"}


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    row = require(df, params["row"], "row variable")
    col = require(df, params["column"], "column variable")
    weight = params.get("weight") or ""
    tab = contingency(df, row, col, weight, ctx)
    n = float(tab.to_numpy().sum())
    row_pct = tab.div(tab.sum(axis=1), axis=0) * 100
    col_pct = tab.div(tab.sum(axis=0), axis=1) * 100
    tot_pct = tab / n * 100
    values: dict[str, Any] = {"n": n}
    for r in tab.index:
        for c in tab.columns:
            values[f"count.{r}.{c}"] = float(tab.loc[r, c])
            values[f"row_pct.{r}.{c}"] = float(row_pct.loc[r, c])
            values[f"col_pct.{r}.{c}"] = float(col_pct.loc[r, c])
            values[f"total_pct.{r}.{c}"] = float(tot_pct.loc[r, c])
    pct = {"row": row_pct, "column": col_pct, "total": tot_pct}.get(params["percent"])
    rows = []
    for r in tab.index:
        rec: dict[str, Any] = {row: r}
        for c in tab.columns:
            rec[c] = tab.loc[r, c]
            if pct is not None:
                rec[f"{c} %"] = pct.loc[r, c]
        rec["Total"] = tab.loc[r].sum()
        rows.append(rec)
    total_rec: dict[str, Any] = {row: "Total", **{c: tab[c].sum() for c in tab.columns}, "Total": n}
    rows.append(total_rec)
    columns: list[tuple[str, str, Any]] = [(row, f"{row} \\ {col}", "text")]
    for c in tab.columns:
        columns.append((c, str(c), "int"))
        if pct is not None:
            columns.append((f"{c} %", "%", "num2"))
    columns.append(("Total", "Total", "int"))
    stacked = tab.stack()
    (top_r, top_c), top_n = stacked.idxmax(), stacked.max()
    out = pd.DataFrame(rows)
    report = ctx.report(
        title=f"{row} × {col}",
        method="Cross-tabulation",
        values=values,
        template_values={
            "row": row,
            "column": col,
            "r": tab.shape[0],
            "c": tab.shape[1],
            "top": f"{top_r} × {top_c}",
            "top_n": int(top_n),
            "percent": params["percent"],
            "percent_text": PCT_TEXT.get(params["percent"], ""),
            "weight": weight,
            "n": int(n),
        },
        tables=[Table(f"{row} × {col}", columns, rows)],
    )
    return {"report": report, "table": out}
