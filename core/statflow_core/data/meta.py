"""Variable metadata carried with tables: labels, value labels and measurement levels.

Stored in ``DataFrame.attrs["statflow"]`` so it travels with the data through the graph. Nodes that build
new tables call :func:`carry` to keep the metadata of the columns they keep.
"""

from __future__ import annotations

import copy
from typing import Any, Literal

import pandas as pd
from pandas.api import types as ptypes

Measure = Literal["nominal", "ordinal", "scale"]
KEY = "statflow"


def get_meta(df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    meta = df.attrs.get(KEY) or {}
    return {
        "labels": dict(meta.get("labels", {})),
        "value_labels": {k: dict(v) for k, v in meta.get("value_labels", {}).items()},
        "measure": dict(meta.get("measure", {})),
    }


def set_meta(
    df: pd.DataFrame,
    *,
    labels: dict[str, str] | None = None,
    value_labels: dict[str, dict[Any, str]] | None = None,
    measure: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Merge metadata into ``df`` (in place) and return it."""
    meta = get_meta(df)
    if labels:
        meta["labels"].update({str(k): str(v) for k, v in labels.items() if v})
    if value_labels:
        meta["value_labels"].update({str(k): dict(v) for k, v in value_labels.items() if v})
    if measure:
        meta["measure"].update({str(k): str(v) for k, v in measure.items() if v})
    df.attrs[KEY] = meta
    return df


def carry(src: pd.DataFrame, dst: pd.DataFrame, rename: dict[str, str] | None = None) -> pd.DataFrame:
    """Copy metadata of columns present in ``dst`` (after an optional rename) from ``src`` to ``dst``."""
    rename = rename or {}
    meta = get_meta(src)
    out: dict[str, dict[str, Any]] = {"labels": {}, "value_labels": {}, "measure": {}}
    for part, values in meta.items():
        for col, v in values.items():
            new = rename.get(col, col)
            if new in dst.columns:
                out[part][new] = copy.deepcopy(v)
    dst.attrs[KEY] = out
    return dst


def drop_columns_meta(df: pd.DataFrame, columns: list[str]) -> None:
    meta = get_meta(df)
    for part in meta.values():
        for c in columns:
            part.pop(c, None)
    df.attrs[KEY] = meta


def infer_measure(series: pd.Series, value_labels: dict[Any, str] | None = None) -> Measure:
    """Best guess of the measurement level (the user can change it with Convert types)."""
    if isinstance(series.dtype, pd.CategoricalDtype):
        return "ordinal" if series.dtype.ordered else "nominal"
    if ptypes.is_bool_dtype(series):
        return "nominal"
    if ptypes.is_numeric_dtype(series):
        if value_labels:
            return "nominal" if len(value_labels) <= 2 else "ordinal"
        return "scale"
    if ptypes.is_datetime64_any_dtype(series):
        return "scale"
    return "nominal"


def measure_of(df: pd.DataFrame, column: str) -> Measure:
    meta = get_meta(df)
    m = meta["measure"].get(column)
    if m in ("nominal", "ordinal", "scale"):
        return m
    return infer_measure(df[column], meta["value_labels"].get(column))


def label_of(df: pd.DataFrame, column: str) -> str:
    return get_meta(df)["labels"].get(column, "")
