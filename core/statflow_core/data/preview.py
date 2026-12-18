"""JSON-safe previews of node outputs for the UI (sampled, fast)."""

from __future__ import annotations

import json
import math
from typing import Any

import pandas as pd
from pandas.api import types as ptypes

PREVIEW_ROWS = 100


def column_kind(series: pd.Series) -> str:
    if ptypes.is_bool_dtype(series):
        return "categorical"
    if ptypes.is_numeric_dtype(series):
        return "numeric"
    if ptypes.is_datetime64_any_dtype(series):
        return "datetime"
    return "categorical"


def table_columns(df: pd.DataFrame) -> list[dict[str, Any]]:
    return [
        {
            "name": str(c),
            "dtype": str(df[c].dtype),
            "kind": column_kind(df[c]),
            "missing": int(df[c].isna().sum()),
        }
        for c in df.columns
    ]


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
    if isinstance(value, dict) and "$schema" in value and "vega" in str(value.get("$schema", "")):
        return {"kind": "chart", "format": "vega-lite", "spec": value}
    if isinstance(value, str):
        return {"kind": "text", "text": value}
    if isinstance(value, bool | int | float):
        v = None if isinstance(value, float) and not math.isfinite(value) else value
        return {"kind": "scalar", "value": v}
    return {"kind": "unknown", "repr": repr(value)[:500]}
