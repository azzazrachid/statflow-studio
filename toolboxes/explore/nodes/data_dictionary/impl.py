"""explore.data_dictionary — variable view: label, type, measurement level, missing, unique, examples."""

from __future__ import annotations

from typing import Any

import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import get_meta, measure_of
from statflow_core.data.preview import column_kind
from statflow_core.nodes.types import NodeContext
from statflow_core.stats.report import Table

COLS = [
    ("variable", "Variable", "text"),
    ("label", "Label", "text"),
    ("type", "Type", "text"),
    ("measure", "Level", "text"),
    ("n", "Valid", "int"),
    ("missing", "Missing", "int"),
    ("missing_pct", "Missing %", "num2"),
    ("unique", "Distinct", "int"),
    ("values", "Values", "text"),
]


def describe_values(s: pd.Series, value_labels: dict[Any, str]) -> str:
    if value_labels:
        return "; ".join(f"{k} = {v}" for k, v in list(value_labels.items())[:8])
    valid = s.dropna()
    if valid.empty:
        return ""
    if ptypes.is_numeric_dtype(s) and not ptypes.is_bool_dtype(s) and valid.nunique() > 12:
        return f"{valid.min():g} to {valid.max():g}"
    if ptypes.is_datetime64_any_dtype(s):
        return f"{valid.min():%Y-%m-%d} to {valid.max():%Y-%m-%d}"
    counts = valid.astype(str).value_counts()
    shown = ", ".join(counts.index[:6])
    return shown + (f", … ({len(counts)} values)" if len(counts) > 6 else "")


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    meta = get_meta(df)
    rows = []
    for c in df.columns:
        s = df[c]
        name = str(c)
        kind = column_kind(s)
        rows.append(
            {
                "variable": name,
                "label": meta["labels"].get(name, ""),
                "type": {"numeric": "number", "categorical": "text/category", "datetime": "date"}[kind],
                "measure": "date" if kind == "datetime" else measure_of(df, name),
                "n": int(s.notna().sum()),
                "missing": int(s.isna().sum()),
                "missing_pct": 100 * float(s.isna().mean()) if len(s) else 0.0,
                "unique": int(s.nunique(dropna=True)),
                "values": describe_values(s, meta["value_labels"].get(name, {})),
            }
        )
    table = pd.DataFrame(rows, columns=[k for k, _, _ in COLS])
    with_missing = table[table["missing"] > 0]
    worst = with_missing.sort_values("missing", ascending=False).head(1)
    values = {"n_rows": len(df), "n_cols": df.shape[1]}
    report = ctx.report(
        title="Data dictionary",
        method="Variable overview",
        values=values,
        template_values={
            **values,
            "n_scale": int((table["measure"] == "scale").sum()),
            "n_ordinal": int((table["measure"] == "ordinal").sum()),
            "n_nominal": int((table["measure"] == "nominal").sum()),
            "n_date": int((table["measure"] == "date").sum()),
            "with_missing": len(with_missing),
            "most_missing": f"{worst['variable'].iloc[0]} ({int(worst['missing'].iloc[0])})"
            if len(worst)
            else "",
        },
        tables=[Table("Variables", COLS, rows)],
    )
    return {"report": report, "table": table}
