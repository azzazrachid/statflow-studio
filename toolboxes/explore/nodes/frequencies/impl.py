"""explore.frequencies — counts, %, valid % and cumulative % (value labels shown when known)."""

from __future__ import annotations

from typing import Any

import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import get_meta
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import level_order
from statflow_core.stats.report import Table

COLS = [
    ("variable", "Variable", "text"),
    ("value", "Value", "text"),
    ("count", "n", "int"),
    ("percent", "%", "num2"),
    ("valid_percent", "Valid %", "num2"),
    ("cumulative_percent", "Cumulative %", "num2"),
]


def frequency_rows(s: pd.Series, name: str, labels: dict[Any, str], order: str) -> list[dict[str, Any]]:
    n = len(s)
    valid = s.dropna()
    counts = valid.value_counts()
    levels = level_order(valid) if order == "values" else list(counts.index)
    rows, cum = [], 0.0
    for lv in levels:
        c = int(counts.get(lv, 0))
        vp = 100 * c / len(valid) if len(valid) else 0.0
        cum += vp
        shown = str(lv) if lv not in labels else f"{labels[lv]} ({lv})"
        rows.append(
            {
                "variable": name,
                "value": shown,
                "key": str(lv),
                "count": c,
                "percent": 100 * c / n,
                "valid_percent": vp,
                "cumulative_percent": cum,
            }
        )
    miss = int(s.isna().sum())
    if miss:
        rows.append(
            {
                "variable": name,
                "value": "Missing",
                "key": "missing",
                "count": miss,
                "percent": 100 * miss / n,
                "valid_percent": None,
                "cumulative_percent": None,
            }
        )
    return rows


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    cols = list(params["columns"])
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise NodeError(
            f"Variable(s) not found: {', '.join(missing)}",
            why="They are not in the data.",
            fix="Pick the variables again.",
            code="unknown_column",
        )
    if not cols:
        cols = [
            str(c)
            for c in df.columns
            if not ptypes.is_numeric_dtype(df[c]) or ptypes.is_bool_dtype(df[c]) or df[c].nunique() <= 10
        ]
        cols = [c for c in cols if df[c].nunique() <= 50]
        if not cols:
            raise NodeError(
                "There are no categorical variables.",
                why="Every column has many different values.",
                fix="Choose the variables yourself.",
                code="no_categorical_columns",
            )
    meta = get_meta(df)
    rows: list[dict[str, Any]] = []
    values: dict[str, Any] = {}
    summary = []
    for c in cols:
        if df[c].nunique() > 200:
            ctx.warn(f"'{c}' has {df[c].nunique()} different values; a frequency table is not useful.")
            continue
        r = frequency_rows(df[c], c, meta["value_labels"].get(c, {}), params["order"])
        rows += r
        for row in r:
            for k in ("count", "percent", "valid_percent"):
                values[f"{c}.{row['key']}.{k}"] = row[k]
        valid_rows = [x for x in r if x["key"] != "missing"]
        top = max(valid_rows, key=lambda x: x["count"]) if valid_rows else None
        summary.append(
            {
                "name": c,
                "k": len(valid_rows),
                "n": len(df),
                "missing": int(df[c].isna().sum()),
                "top": top["value"] if top else "—",
                "top_pct": top["valid_percent"] if top else None,
            }
        )
    table = pd.DataFrame(rows, columns=[k for k, _, _ in COLS])
    report = ctx.report(
        title="Frequencies: " + ", ".join(cols),
        method="Frequency table",
        values=values,
        template_values={"variables": summary},
        tables=[Table("Frequencies", COLS, rows)],
    )
    return {"report": report, "table": table}
