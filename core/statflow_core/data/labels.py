"""Value labels from SPSS/Stata files: apply them as categories and keep them as metadata."""

from __future__ import annotations

from typing import Any

import pandas as pd

from statflow_core.data.meta import set_meta


def _code_key(v: Any) -> tuple[int, float, str]:
    """Numbers by value (numpy and Python floats alike), then text."""
    try:
        return (0, float(v), "")
    except (TypeError, ValueError):
        return (1, 0.0, str(v))


def labelled_table(df: pd.DataFrame, meta: Any, apply_labels: bool, measures: dict[str, str]) -> pd.DataFrame:
    """Apply value labels as categories (ordered for ordinal variables) and attach metadata."""
    value_labels: dict[str, dict[Any, str]] = {
        c: {k: str(v) for k, v in m.items()} for c, m in (meta.variable_value_labels or {}).items()
    }
    if apply_labels:
        for col, mapping in value_labels.items():
            if col not in df.columns:
                continue
            codes = sorted(set(mapping) | set(df[col].dropna().unique()), key=_code_key)
            order = [mapping.get(code, str(code)) for code in codes]
            order = list(dict.fromkeys(order))
            mapped = df[col].map(lambda v, m=mapping: m.get(v, v if pd.isna(v) else str(v)))
            df[col] = pd.Categorical(mapped, categories=order, ordered=measures.get(col) == "ordinal")
    labels = {c: lab for c, lab in (meta.column_names_to_labels or {}).items() if lab}
    set_meta(df, labels=labels, value_labels=value_labels, measure=measures)
    return df
