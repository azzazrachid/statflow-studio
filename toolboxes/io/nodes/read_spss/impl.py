"""io.read_spss — SPSS .sav/.zsav/.por with variable labels, value labels and measurement levels."""

from __future__ import annotations

from typing import Any

from statflow_core.data.io import clean_columns, friendly_read_error, require_file
from statflow_core.data.labels import labelled_table
from statflow_core.nodes.types import NodeContext

MEASURE = {"nominal": "nominal", "ordinal": "ordinal", "scale": "scale"}


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    import pyreadstat

    path = require_file(params["path"])
    enc = None if params["encoding"] == "auto" else params["encoding"]
    try:
        if path.suffix.lower() == ".por":
            df, meta = pyreadstat.read_por(str(path))
        else:
            df, meta = pyreadstat.read_sav(str(path), encoding=enc)
    except Exception as exc:
        raise friendly_read_error(path, exc, "an SPSS data file") from exc
    measures = {
        c: MEASURE[m] for c, m in (getattr(meta, "variable_measure", None) or {}).items() if m in MEASURE
    }
    df = labelled_table(df, meta, params["apply_labels"], measures)
    df = clean_columns(df, ctx)
    n_labels = len(meta.variable_value_labels or {})
    ctx.extra["interpretation"] = ctx.interpret(rows=len(df), cols=df.shape[1], n_labels=n_labels)
    return {"table": df}
