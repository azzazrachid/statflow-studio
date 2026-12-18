"""prep.dates — parse dates (day-first default for fr/ar locales) and add parts and durations."""

from __future__ import annotations

from typing import Any

import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import carry, set_meta
from statflow_core.nodes.types import NodeContext, NodeError


def parse_dates(s: pd.Series, fmt: str) -> pd.Series:
    if ptypes.is_datetime64_any_dtype(s):
        return s
    if fmt == "excel_serial":
        return pd.to_datetime(pd.to_numeric(s, errors="coerce"), unit="D", origin="1899-12-30")
    text = s.astype("string").str.strip()
    if fmt == "iso":
        return pd.to_datetime(text, errors="coerce", format="ISO8601")
    if fmt == "month_first":
        return pd.to_datetime(text, errors="coerce", dayfirst=False, format="mixed")
    if fmt == "day_first":
        return pd.to_datetime(text, errors="coerce", dayfirst=True, format="mixed")
    iso = pd.to_datetime(text, errors="coerce", format="ISO8601")
    if iso.notna().sum() >= 0.9 * text.notna().sum():
        return iso
    return pd.to_datetime(text, errors="coerce", dayfirst=True, format="mixed")


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    col = params["column"]
    if col not in df.columns:
        raise NodeError(f"Variable '{col}' not found.", why="", fix="Pick it again.", code="unknown_column")
    d = parse_dates(df[col], params["format"])
    total = int(df[col].notna().sum())
    parsed = int(d.notna().sum())
    if total and parsed == 0:
        raise NodeError(
            f"No value of '{col}' could be read as a date.",
            why=f"Example: {df[col].dropna().iloc[0]!r}.",
            fix="Choose the date format explicitly.",
            code="not_a_date",
        )
    if parsed < total:
        ctx.warn(f"{total - parsed} value(s) of '{col}' could not be read as dates and became missing.")
    out = carry(df, df.copy())
    out[col] = d
    measures = {}
    for part, attr in (("year", "year"), ("month", "month"), ("day", "day"), ("quarter", "quarter")):
        if params[part]:
            out[f"{col}_{part}"] = getattr(d.dt, attr).astype("Int64")
            measures[f"{col}_{part}"] = "ordinal" if part in ("month", "quarter") else "scale"
    if params["weekday"]:
        out[f"{col}_weekday"] = (d.dt.day_of_week + 1).astype("Int64")
        measures[f"{col}_weekday"] = "nominal"
    other = params["days_until"]
    if other:
        if other not in df.columns:
            raise NodeError(
                f"Variable '{other}' not found.", why="", fix="Pick it again.", code="unknown_column"
            )
        out[f"days_{col}_to_{other}"] = (parse_dates(df[other], params["format"]) - d).dt.days
    set_meta(out, measure=measures)
    ctx.extra["interpretation"] = ctx.interpret(parsed=parsed, total=total, failed=total - parsed)
    return {"table": out}
