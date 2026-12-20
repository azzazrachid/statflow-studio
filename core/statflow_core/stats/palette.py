"""Colour-blind-safe categorical palette (Okabe & Ito, 2008), shared by all charts."""

from __future__ import annotations

from typing import Any

OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#F0E442", "#000000"]
ACCENT = OKABE_ITO[0]
SCHEMA = "https://vega.github.io/schema/vega-lite/v5.json"


CHART_THEMES = ("standard", "apa", "minimal")
_BLACK = "#000000"


def apply_theme(spec: dict[str, Any], theme: str | None) -> dict[str, Any]:
    """Chart look shared by the chart nodes. ``standard`` returns the spec unchanged (identical results).

    ``apa`` follows APA 7 figure style: no grid lines, black axes and text, a plain sans-serif font, no frame.
    ``minimal``: no axis lines or ticks, faint horizontal guides only.
    """
    if not theme or theme == "standard":
        return spec
    out = dict(spec)
    config = dict(out.get("config") or {})
    if theme == "apa":
        config.update(
            {
                "font": "Arial",
                "background": "#ffffff",
                "view": {"stroke": None},
                "axis": {
                    **(config.get("axis") or {}),
                    "grid": False,
                    "domainColor": _BLACK,
                    "tickColor": _BLACK,
                    "labelColor": _BLACK,
                    "titleColor": _BLACK,
                    "titleFontWeight": "normal",
                    "labelFontSize": 11,
                    "titleFontSize": 12,
                },
                "legend": {"labelColor": _BLACK, "titleColor": _BLACK, "titleFontWeight": "normal"},
                "title": {"anchor": "start", "fontWeight": "normal", "fontStyle": "italic", "color": _BLACK},
            }
        )
    elif theme == "minimal":
        config.update(
            {
                "view": {"stroke": None},
                "axis": {
                    **(config.get("axis") or {}),
                    "domain": False,
                    "ticks": False,
                    "gridColor": "#eeeeee",
                },
                "axisX": {"grid": False},
                "title": {"anchor": "start", "fontWeight": "normal"},
            }
        )
    out["config"] = config
    return out
