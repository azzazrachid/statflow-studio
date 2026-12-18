"""APA 7 number formatting (Publication Manual, 7th ed., §6.36 and §6.44).

- Statistics with two decimals; p-values with three decimals, exact unless < .001.
- No leading zero for values that cannot exceed 1 (p, r, η², Cramér's V, R²).
"""

from __future__ import annotations

import math
from typing import Any


def _finite(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def num(x: Any, digits: int = 2) -> str:
    v = _finite(x)
    if v is None:
        return "—"
    if v != 0 and abs(v) < 0.5 * 10**-digits:
        # keep sign and show it is tiny instead of printing 0.00
        return f"{v:.{digits}g}" if abs(v) >= 1e-4 else f"{v:.1e}"
    s = f"{v:.{digits}f}"
    return "0." + "0" * digits if s.startswith("-") and float(s) == 0 else s


def bounded(x: Any, digits: int = 2) -> str:
    """Values in [-1, 1] without the leading zero: .45, -.87."""
    v = _finite(x)
    if v is None:
        return "—"
    s = f"{v:.{digits}f}"
    if s.startswith("0."):
        return s[1:]
    if s.startswith("-0."):
        return "-" + s[2:]
    return s


def p_value(p: Any) -> str:
    """'< .001' or '= .016' (to be written after an italic p)."""
    v = _finite(p)
    if v is None:
        return "= —"
    if v < 0.001:
        return "< .001"
    if v >= 0.9995:
        return "> .999"
    return "= " + bounded(v, 3)


def p_text(p: Any) -> str:
    return "p " + p_value(p)


def df_text(df: Any) -> str:
    v = _finite(df)
    if v is None:
        return "—"
    return str(round(v)) if abs(v - round(v)) < 1e-9 else f"{v:.2f}"


def ci_text(low: Any, high: Any, digits: int = 2, level: float = 0.95) -> str:
    return f"{round(level * 100)}% CI [{num(low, digits)}, {num(high, digits)}]"


def significant(p: Any, alpha: float = 0.05) -> bool:
    v = _finite(p)
    return v is not None and v < alpha
