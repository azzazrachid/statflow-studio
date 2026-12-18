"""The `report_block` output: a three-layer statistical result (ADR 0010).

Layer 1 *answer*  — one sentence a non-statistician can act on.
Layer 2 *explanation* — plain language, with effect size and what it means.
Layer 3 *technical* — APA-style result line, plus tables and assumption checks.

All text comes from the node's ``interpretation_template`` filled with the computed ``values``; nodes never
write numbers into prose themselves. ``values`` is a flat mapping used by reference tests and (Phase 2)
the number-grounding validator of the Flow Guide.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np

Status = Literal["green", "amber", "red", "grey"]
ColumnFormat = Literal["text", "int", "num2", "num3", "num4", "p", "bounded", "pct", "df"]


def json_safe(value: Any) -> Any:
    """Convert numpy scalars, NaN and infinities into JSON-friendly Python values."""
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [json_safe(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


@dataclass
class Check:
    """One assumption check shown as a traffic light."""

    id: str
    label: str
    status: Status
    detail: str
    fix: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "label": self.label,
            "status": self.status,
            "detail": self.detail,
            "fix": self.fix,
        }


@dataclass
class Table:
    title: str
    columns: list[tuple[str, str, ColumnFormat]]  # key, label, format
    rows: list[dict[str, Any]]
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "columns": [{"key": k, "label": label, "format": f} for k, label, f in self.columns],
            "rows": json_safe(self.rows),
            "note": self.note,
        }


@dataclass
class Report:
    title: str
    method: str
    values: dict[str, Any]
    answer: str = ""
    explanation: str = ""
    technical: str = ""
    tables: list[Table] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    alternatives: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)
    charts: list[dict[str, Any]] = field(default_factory=list)  # Vega-Lite specs (e.g. residual plots)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "report",
            "title": self.title,
            "method": self.method,
            "answer": self.answer,
            "explanation": self.explanation,
            "technical": self.technical,
            "values": json_safe(self.values),
            "tables": [t.to_dict() for t in self.tables],
            "assumptions": [c.to_dict() for c in self.checks],
            "alternatives": json_safe(self.alternatives),
            "warnings": list(self.warnings),
            "citations": list(self.citations),
            "charts": json_safe(self.charts),
        }

    def overall_status(self) -> Status:
        order = {"red": 3, "amber": 2, "green": 1, "grey": 0}
        return max((c.status for c in self.checks), key=lambda s: order[s], default="grey")
