"""io.read_excel — read one sheet of an .xlsx workbook (openpyxl, read-only)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from statflow_core.data.io import clean_columns, friendly_read_error, require_file
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    path = require_file(params["path"])
    if path.suffix.lower() == ".xls":
        raise NodeError(
            "Old Excel files (.xls) are not supported.",
            why="Only .xlsx workbooks can be read.",
            fix="Open the file in Excel or LibreOffice and save it as .xlsx.",
            code="unsupported_format",
        )
    try:
        book = pd.ExcelFile(path, engine="openpyxl")
    except Exception as exc:
        raise friendly_read_error(path, exc, "an Excel workbook") from exc
    sheets = [str(s) for s in book.sheet_names]
    sheet = params["sheet"] or sheets[0]
    if sheet not in sheets:
        raise NodeError(
            f"There is no sheet called '{sheet}'.",
            why=f"The sheets are: {', '.join(sheets)}.",
            fix="Type one of these names, or leave Sheet empty for the first sheet.",
            code="unknown_sheet",
        )
    try:
        df = pd.read_excel(book, sheet_name=sheet, header=params["header_row"] - 1)
    except Exception as exc:
        raise friendly_read_error(path, exc, "an Excel workbook") from exc
    df = df.dropna(how="all").dropna(axis=1, how="all")
    if df.empty:
        raise NodeError(
            f"Sheet '{sheet}' has no data.",
            why="All cells are empty.",
            fix="Choose another sheet.",
            code="empty_file",
        )
    if len(sheets) > 1 and not params["sheet"]:
        ctx.warn(f"The workbook has {len(sheets)} sheets ({', '.join(sheets[:6])}); the first one was read.")
    df = clean_columns(df, ctx)
    ctx.extra["sheets"] = sheets
    ctx.extra["interpretation"] = ctx.interpret(rows=len(df), cols=df.shape[1], sheet=sheet)
    return {"table": df}
