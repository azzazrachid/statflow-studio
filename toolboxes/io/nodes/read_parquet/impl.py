"""io.read_parquet — Parquet via PyArrow."""

from __future__ import annotations

from typing import Any

import pandas as pd

from statflow_core.data.io import clean_columns, friendly_read_error, require_file
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    path = require_file(params["path"])
    cols = [c.strip() for c in params["columns"].split(",") if c.strip()] or None
    try:
        df = pd.read_parquet(path, columns=cols, engine="pyarrow")
    except (KeyError, ValueError) as exc:
        if cols:
            raise NodeError(
                "Some requested columns are not in the file.",
                why=str(exc)[:300],
                fix="Check the column names, or leave 'Only these columns' empty.",
                code="unknown_column",
            ) from exc
        raise friendly_read_error(path, exc, "a Parquet") from exc
    except Exception as exc:
        raise friendly_read_error(path, exc, "a Parquet") from exc
    df = clean_columns(df, ctx)
    ctx.extra["interpretation"] = ctx.interpret(rows=len(df), cols=df.shape[1])
    return {"table": df}
