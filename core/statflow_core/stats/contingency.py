"""Contingency tables shared by Cross-tabulation and the chi-square test (same ordering and weighting)."""

from __future__ import annotations

import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.columns import complete, level_order, numeric


def contingency(df: pd.DataFrame, row: str, column: str, weight: str, ctx: NodeContext) -> pd.DataFrame:
    cols = [row, column] + ([weight] if weight else [])
    data = complete(df, cols, ctx)
    w = numeric(data, weight, "counts column") if weight else pd.Series(1.0, index=data.index)
    if (w < 0).any():
        raise NodeError(
            "The counts column contains negative numbers.",
            why="Counts cannot be negative.",
            fix="Check the counts column.",
            code="negative_counts",
        )
    tab = w.groupby([data[row], data[column]]).sum().unstack(fill_value=0)
    rows, cols_ = level_order(data[row]), level_order(data[column])
    tab = tab.reindex(index=rows, columns=cols_, fill_value=0)
    tab.index = [str(v) for v in tab.index]
    tab.columns = [str(v) for v in tab.columns]
    return tab
