"""Recognise ordered answer scales (Likert-type) in text columns — shared by Data quality and the advisor."""

from __future__ import annotations

import pandas as pd
from pandas.api import types as ptypes

# Ordered answer scales (lower case), en / fr / ar. A text column using only these words is probably ordinal.
ORDINAL_SCALES = [
    ["very low", "low", "medium", "high", "very high"],
    ["never", "rarely", "sometimes", "often", "always"],
    ["strongly disagree", "disagree", "neutral", "agree", "strongly agree"],
    ["very dissatisfied", "dissatisfied", "neutral", "satisfied", "very satisfied"],
    ["poor", "fair", "good", "very good", "excellent"],
    ["très faible", "faible", "moyen", "élevé", "très élevé"],
    ["jamais", "rarement", "parfois", "souvent", "toujours"],
    ["pas du tout d'accord", "pas d'accord", "neutre", "d'accord", "tout à fait d'accord"],
    ["منخفض جدا", "منخفض", "متوسط", "مرتفع", "مرتفع جدا"],
    ["أبدا", "نادرا", "أحيانا", "غالبا", "دائما"],
]


def ordinal_order(s: pd.Series) -> list[str]:
    """The values of ``s`` in scale order if they all come from one known ordered scale, else ``[]``."""
    if ptypes.is_numeric_dtype(s) or (isinstance(s.dtype, pd.CategoricalDtype) and s.dtype.ordered):
        return []
    values = [str(v) for v in s.dropna().unique()]
    if not 2 < len(values) <= 7:
        return []
    low = {v.strip().casefold(): v for v in values}
    for scale in ORDINAL_SCALES:
        if set(low) <= set(scale):
            return [low[w] for w in scale if w in low]
    return []


def looks_like_likert(s: pd.Series) -> bool:
    """Whole numbers with 3–11 distinct values within a short range (e.g. 1–5, 0–10): a rating item."""
    if not ptypes.is_numeric_dtype(s) or ptypes.is_bool_dtype(s):
        return False
    x = s.dropna()
    if x.empty or not (x == x.round()).all():
        return False
    distinct = x.nunique()
    return 3 <= distinct <= 11 and x.min() >= 0 and x.max() <= 10


def scale_codes(s: pd.Series) -> dict[str, int]:
    """Map each answer of ``s`` to its 1-based position on the known scale that contains all of them.

    Positions refer to the full scale, so a column that only uses "agree" and "strongly agree" still gets
    4 and 5. Returns ``{}`` when the answers do not all come from one known scale.
    """
    if ptypes.is_numeric_dtype(s):
        return {}
    values = [str(v) for v in s.dropna().unique()]
    if not values:
        return {}
    low = {v: v.strip().casefold() for v in values}
    for scale in ORDINAL_SCALES:
        if set(low.values()) <= set(scale):
            return {v: scale.index(w) + 1 for v, w in low.items()}
    return {}


def scale_labels(codes: dict[str, int]) -> dict[int, str]:
    """Value labels for the codes found (original spelling of the answers)."""
    return {code: answer for answer, code in sorted(codes.items(), key=lambda kv: kv[1])}
