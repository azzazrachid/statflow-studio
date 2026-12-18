"""Data profile: what each column is (measurement level, labels, levels) — metadata only, never raw rows.

The profile is what the planner and the optional AI see by default (§9: metadata and summaries only).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import get_meta
from statflow_core.data.scales import looks_like_likert, ordinal_order

MAX_LEVELS = 30


@dataclass
class ColumnProfile:
    name: str
    measure: str  # scale | ordinal | nominal | binary
    kind: str  # numeric | categorical | datetime
    n: int
    missing: int
    unique: int
    label: str = ""
    levels: list[str] = field(default_factory=list)
    likert: bool = False
    mean: float | None = None
    sd: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DataProfile:
    n_rows: int
    columns: list[ColumnProfile]

    def column(self, name: str) -> ColumnProfile | None:
        return next((c for c in self.columns if c.name == name), None)

    def to_dict(self) -> dict[str, Any]:
        return {"n_rows": self.n_rows, "columns": [c.to_dict() for c in self.columns]}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> DataProfile:
        return cls(int(d["n_rows"]), [ColumnProfile(**c) for c in d["columns"]])


def _levels(s: pd.Series) -> list[str]:
    if isinstance(s.dtype, pd.CategoricalDtype):
        return [str(v) for v in s.cat.categories if (s == v).any()][:MAX_LEVELS]
    order = ordinal_order(s)
    if order:
        return order
    values = s.dropna().unique()
    try:
        values = sorted(values)
    except TypeError:
        values = sorted(values, key=str)
    return [str(v) for v in values][:MAX_LEVELS]


def measure_level(s: pd.Series, declared: str | None = None) -> str:
    """scale | ordinal | nominal | binary — binary wins whenever exactly two values occur."""
    unique = s.dropna().nunique()
    if unique == 2:
        return "binary"
    if declared in ("nominal", "ordinal", "scale"):
        return declared
    if isinstance(s.dtype, pd.CategoricalDtype):
        return "ordinal" if s.dtype.ordered else "nominal"
    if ptypes.is_bool_dtype(s):
        return "binary"
    if ptypes.is_numeric_dtype(s):
        return "scale"
    if ordinal_order(s):
        return "ordinal"
    return "nominal"


def profile(df: pd.DataFrame) -> DataProfile:
    meta = get_meta(df)
    labels = meta.get("labels", {})
    declared = meta.get("measure", {})
    cols: list[ColumnProfile] = []
    for name in df.columns:
        s = df[name]
        key = str(name)
        kind = (
            "datetime"
            if ptypes.is_datetime64_any_dtype(s)
            else "numeric"
            if ptypes.is_numeric_dtype(s) and not ptypes.is_bool_dtype(s)
            else "categorical"
        )
        measure = measure_level(s, declared.get(key))
        unique = int(s.nunique(dropna=True))
        likert = looks_like_likert(s)
        col = ColumnProfile(
            name=key,
            measure=measure,
            kind=kind,
            n=int(s.notna().sum()),
            missing=int(s.isna().sum()),
            unique=unique,
            label=str(labels.get(key, "")),
            levels=_levels(s) if (kind != "numeric" or unique <= 12) and unique <= MAX_LEVELS else [],
            likert=likert,
        )
        if kind == "numeric" and col.n:
            col.mean = float(s.mean())
            col.sd = float(s.std()) if col.n > 1 else None
        cols.append(col)
    return DataProfile(len(df), cols)
