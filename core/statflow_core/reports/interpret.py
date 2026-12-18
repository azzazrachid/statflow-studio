"""Render interpretation templates (Jinja) with values coming only from executed node outputs."""

from __future__ import annotations

import math
import re
from typing import Any

from jinja2 import StrictUndefined
from jinja2.sandbox import SandboxedEnvironment

from statflow_core.stats import apa


def fmt_number(value: Any, digits: int = 2) -> str:
    """Display rounding used everywhere in the UI (and by the number-grounding validator later)."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if not math.isfinite(v):
        return "—"
    if v != 0 and abs(v) < 10 ** (-digits):
        return f"{v:.{digits}g}"
    return f"{v:.{digits}f}"


_env = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False, trim_blocks=True, lstrip_blocks=True)
_env.filters["fmt"] = fmt_number
_env.filters["num"] = apa.num
_env.filters["apa"] = apa.bounded
_env.filters["p"] = apa.p_value
_env.filters["df"] = apa.df_text
_env.filters["pct"] = lambda v, d=1: "—" if v is None else f"{float(v) * 100:.{d}f}%"
_env.globals["ci"] = apa.ci_text


def render_interpretation(template: str, values: dict[str, Any]) -> str:
    text = _env.from_string(template).render(**values)
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", text)).strip()
