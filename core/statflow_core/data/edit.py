"""Small hand edits of a table (the spreadsheet in the Data tab), applied to the whole data.

The interface sends operations by position (the preview shows the first rows in order); the engine applies
them to the full table, saves the result as a CSV and the interface adds it as a new data node. A cell
value starting with ``=`` is a formula, evaluated with StatFlow's safe expression language on its row.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from statflow_core.data.expressions import evaluate_series
from statflow_core.nodes.types import NodeError

MAX_EDITS = 5000


def same(a: Any, b: Any) -> bool:
    """Equality that treats two missing values as equal."""
    try:
        if pd.isna(a) and pd.isna(b):
            return True
    except (TypeError, ValueError):
        pass
    try:
        return bool(a == b)
    except (TypeError, ValueError):
        return False


TRUE_WORDS = {"true", "yes", "1", "vrai", "oui", "نعم"}
FALSE_WORDS = {"false", "no", "0", "faux", "non", "لا"}


def coerce(series: pd.Series, value: Any) -> Any:
    """The typed value for a cell of ``series``: numbers stay numbers, dates stay dates."""
    if value is None:
        return None
    text = str(value)
    if text == "" and not pd.api.types.is_object_dtype(series):
        return None
    if isinstance(series.dtype, pd.CategoricalDtype):
        # "2" typed in a column of numeric codes is the existing category 2, not new text.
        for category in series.cat.categories:
            if str(category) == text:
                return category
        return text
    if pd.api.types.is_bool_dtype(series):
        word = text.strip().lower()
        if word in TRUE_WORDS:
            return True
        if word in FALSE_WORDS:
            return False
        raise NodeError(
            f"'{text}' is not true or false for the column '{series.name}'.",
            why="The column holds yes/no values.",
            fix="Type true or false (yes or no), or leave the cell empty.",
            code="not_a_boolean",
        )
    if pd.api.types.is_numeric_dtype(series):
        try:
            return float(text.replace(",", "."))
        except ValueError:
            raise NodeError(
                f"'{text}' is not a number for the column '{series.name}'.",
                why="The column holds numbers.",
                fix="Type a number, or leave the cell empty.",
                code="not_a_number",
            ) from None
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(text, errors="coerce")
    return text


def put(df: pd.DataFrame, row: int, column: str, value: Any) -> None:
    """Write one cell, widening the column when the value does not fit its type.

    A new label is added to a categorical column (it stays labelled), an integer column takes a decimal
    by becoming float, and anything else falls back to a general (object) column instead of failing.
    """
    series = df[column]
    missing = value is None or (not isinstance(value, str) and bool(pd.isna(value)))
    if isinstance(series.dtype, pd.CategoricalDtype) and not missing and value not in series.cat.categories:
        df[column] = series.cat.add_categories([value])
    try:
        df.at[row, column] = value
        return
    except (TypeError, ValueError):
        pass
    numeric = isinstance(value, (int, float)) and not isinstance(value, bool)
    if (
        pd.api.types.is_numeric_dtype(series)
        and not pd.api.types.is_bool_dtype(series)
        and (numeric or missing)
    ):
        df[column] = series.astype("float64")
    else:
        df[column] = series.astype(object)
    df.at[row, column] = value


def restore_types(df: pd.DataFrame, dtypes: pd.Series) -> None:
    """After adding a row, give integer and yes/no columns their type back when the new value fits it."""
    for column, dtype in dtypes.items():
        if column not in df.columns or df[column].dtype == dtype or df[column].isna().any():
            continue
        if pd.api.types.is_bool_dtype(dtype) and df[column].map(lambda v: isinstance(v, bool)).all():
            df[column] = df[column].astype(dtype)
        elif pd.api.types.is_integer_dtype(dtype):
            values = pd.to_numeric(df[column], errors="coerce")
            if values.notna().all() and (values % 1 == 0).all():
                df[column] = values.astype(dtype)


def row_of(e: dict[str, Any]) -> int:
    try:
        return int(e["row"])
    except (KeyError, TypeError, ValueError):
        raise NodeError(
            "An edit does not say which row it changes.",
            why="The edit sent by the Data tab is incomplete.",
            fix="Reopen the Data tab and edit again.",
            code="bad_edit",
        ) from None


def cell_value(df: pd.DataFrame, row: int, column: str, raw: Any) -> Any:
    text = "" if raw is None else str(raw)
    if text.startswith("="):
        formula = text[1:].strip()
        if not formula:
            return None
        return evaluate_series(df.iloc[[row]], formula).iloc[0]
    return coerce(df[column], raw)


def apply_edits(df: pd.DataFrame, edits: list[dict[str, Any]]) -> tuple[pd.DataFrame, int]:
    """Apply the operations in order (later ones see earlier ones) and count the real changes."""
    if len(edits) > MAX_EDITS:
        raise NodeError(
            f"Too many edits at once ({len(edits)}; at most {MAX_EDITS}).",
            why="Each edit is checked one by one.",
            fix="Save what you have, then edit the result again.",
            code="too_many_edits",
        )
    out = df.reset_index(drop=True).copy()
    deletes: set[int] = set()
    changed = 0
    for e in edits:
        op = str(e.get("op") or "set")
        if op == "set":
            row, column = row_of(e), str(e.get("column"))
            if column not in out.columns:
                raise NodeError(
                    f"The column '{column}' no longer exists.",
                    why="The data changed since the preview.",
                    fix="Reopen the Data tab and edit again.",
                    code="unknown_column",
                )
            if not 0 <= row < len(out):
                raise NodeError(
                    f"The row {row + 1} does not exist any more.",
                    why="The data changed since the preview.",
                    fix="Reopen the Data tab and edit again.",
                    code="unknown_row",
                )
            value = cell_value(out, row, column, e.get("value"))
            if not same(out.at[row, column], value):
                put(out, row, column, value)
                changed += 1
        elif op == "delete_row":
            deletes.add(row_of(e))
        elif op == "add_row":
            values = e.get("values") or {}
            typed = {c: coerce(out[c], values.get(c)) for c in out.columns}
            row = len(out)
            before = out.dtypes
            out = out.reindex(range(row + 1))
            for c, v in typed.items():
                if v is not None:
                    put(out, row, c, v)
            restore_types(out, before)
            changed += 1
        elif op == "add_column":
            name = str(e.get("name") or "").strip()
            if not name:
                raise NodeError("Give the new column a name.", code="missing_name")
            if name in out.columns:
                raise NodeError(
                    f"A column named '{name}' already exists.",
                    why="Column names are unique.",
                    fix="Choose another name.",
                    code="duplicate_column",
                )
            formula = str(e.get("formula") or "").strip().lstrip("=")
            out[name] = evaluate_series(out, formula) if formula else None
            changed += 1
        elif op == "delete_column":
            column = str(e.get("column"))
            if column in out.columns:
                out = out.drop(columns=column)
                changed += 1
        else:
            raise NodeError(
                f"Unknown edit '{op}'.",
                why="The Data tab sent an operation this version does not know.",
                fix="Update StatFlow Studio, or reopen the Data tab and edit again.",
                code="bad_edit",
            )
    if deletes:
        bad = sorted(r for r in deletes if not 0 <= r < len(out))
        if bad:
            raise NodeError(
                f"The row {bad[0] + 1} does not exist any more.",
                why="The data changed since the preview.",
                fix="Reopen the Data tab and edit again.",
                code="unknown_row",
            )
        out = out.drop(index=sorted(deletes)).reset_index(drop=True)
        changed += len(deletes)
    return out, changed
