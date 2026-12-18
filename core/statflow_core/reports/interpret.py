"""Render interpretation templates (Jinja) with values coming only from executed node outputs."""

from __future__ import annotations

import math
import re
from typing import Any

from jinja2 import StrictUndefined
from jinja2.sandbox import SandboxedEnvironment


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


def render_interpretation(template: str, values: dict[str, Any]) -> str:
    text = _env.from_string(template).render(**values)
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", text)).strip()
