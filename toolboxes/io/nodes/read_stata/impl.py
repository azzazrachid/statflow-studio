"""io.read_stata — Stata .dta with variable and value labels (measurement levels are guessed)."""

from __future__ import annotations

from typing import Any

from statflow_core.data.io import clean_columns, friendly_read_error, require_file
from statflow_core.data.labels import labelled_table
from statflow_core.nodes.types import NodeContext


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    import pyreadstat

    path = require_file(params["path"])
    try:
        df, meta = pyreadstat.read_dta(str(path))
    except Exception as exc:
        raise friendly_read_error(path, exc, "a Stata data file") from exc
    df = labelled_table(df, meta, params["apply_labels"], {})
    df = clean_columns(df, ctx)
    ctx.extra["interpretation"] = ctx.interpret(
        rows=len(df), cols=df.shape[1], n_labels=len(meta.variable_value_labels or {})
    )
    return {"table": df}
