"""JSON-safe previews of node outputs for the UI (sampled, fast)."""

from __future__ import annotations

import json
import math
from typing import Any

import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import get_meta, measure_of
from statflow_core.stats.columns import level_order
from statflow_core.stats.report import Report

PREVIEW_ROWS = 100
MAX_LEVELS = 50


def column_kind(series: pd.Series) -> str:
    if ptypes.is_bool_dtype(series):
        return "categorical"
    if ptypes.is_numeric_dtype(series):
        return "numeric"
    if ptypes.is_datetime64_any_dtype(series):
        return "datetime"
    return "categorical"


def table_columns(df: pd.DataFrame) -> list[dict[str, Any]]:
    meta = get_meta(df)
    cols = []
    for c in df.columns:
        name = str(c)
        s = df[c]
        kind = column_kind(s)
        info: dict[str, Any] = {
            "name": name,
            "dtype": str(s.dtype),
            "kind": kind,
            "missing": int(s.isna().sum()),
            "measure": measure_of(df, c),
        }
        if meta["labels"].get(name):
            info["label"] = meta["labels"][name]
        limit = MAX_LEVELS if kind == "categorical" else 12 if kind == "numeric" else -1
        # exact shortcut: if the first rows already have too many values, the whole column has too
        if limit >= 0 and len(s) > 1000 and s.iloc[:1000].nunique(dropna=True) > limit:
            has_levels = False
        else:
            has_levels = limit >= 0 and int(s.nunique(dropna=True)) <= limit
        if has_levels:
            # numeric codes (e.g. 0/1, 1–5) can also be used as groups
            info["levels"] = [str(v) for v in level_order(s)]
        cols.append(info)
    return cols


def make_preview(value: Any, rows: int = PREVIEW_ROWS) -> dict[str, Any]:
    if isinstance(value, pd.DataFrame):
        head = value.head(rows)
        payload = json.loads(head.to_json(orient="split", date_format="iso", index=False))
        return {
            "kind": "table",
            "n_rows": int(value.shape[0]),
            "n_cols": int(value.shape[1]),
            "columns": table_columns(value),
            "rows": payload["data"],
            "truncated": bool(value.shape[0] > rows),
        }
    if isinstance(value, Report):
        return value.to_dict()
    if isinstance(value, dict) and "$schema" in value and "vega" in str(value.get("$schema", "")):
        return {"kind": "chart", "format": "vega-lite", "spec": value}
    if isinstance(value, str):
        return {"kind": "text", "text": value}
    if isinstance(value, bool | int | float):
        v = None if isinstance(value, float) and not math.isfinite(value) else value
        return {"kind": "scalar", "value": v}
    return {"kind": "unknown", "repr": repr(value)[:500]}
