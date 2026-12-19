"""Migrations of built-in nodes (ADR 0023). Each function is idempotent and documented with its reason."""

from __future__ import annotations

from typing import Any

from statflow_core.project.migrations import migration


@migration("viz.histogram", "2.0.0")
def histogram_bins_rule(p: dict[str, Any]) -> dict[str, Any]:
    """v1 had one ``bins`` setting where 0 meant automatic; v2 has ``bins_rule`` plus ``bins`` (>= 1)."""
    if "bins_rule" in p:
        return p
    bins = p.get("bins")
    if bins in (None, "", 0, "0"):
        p.pop("bins", None)
        p["bins_rule"] = "auto"
    else:
        p["bins_rule"] = "count"
    return p
