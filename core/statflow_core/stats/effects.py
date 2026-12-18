"""Effect-size magnitude words (Cohen, 1988; conventional benchmarks — context matters more)."""

from __future__ import annotations

import math


def _word(value: float | None, cuts: tuple[float, float, float]) -> str:
    if value is None or not math.isfinite(value):
        return "unknown"
    a = abs(value)
    if a < cuts[0]:
        return "negligible"
    if a < cuts[1]:
        return "small"
    if a < cuts[2]:
        return "medium"
    return "large"


def d_magnitude(d: float | None) -> str:
    return _word(d, (0.2, 0.5, 0.8))


def r_magnitude(r: float | None) -> str:
    return _word(r, (0.1, 0.3, 0.5))


def eta_magnitude(eta_sq: float | None) -> str:
    return _word(eta_sq, (0.01, 0.06, 0.14))


def v_magnitude(v: float | None, df_star: int = 1) -> str:
    """Cramér's V benchmarks depend on min(rows, cols) − 1 (Cohen, 1988, Table 7.2.1 via w = V·√df*)."""
    if v is None or not math.isfinite(v):
        return "unknown"
    return _word(v * math.sqrt(max(df_star, 1)), (0.1, 0.3, 0.5))


def direction(r: float | None) -> str:
    if r is None or not math.isfinite(r) or r == 0:
        return "no"
    return "positive" if r > 0 else "negative"
