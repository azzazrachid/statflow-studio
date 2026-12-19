"""Report themes: the same content, three looks (APA, Corporate, Minimal).

A theme changes fonts, colours and table rules only — never which results or numbers are shown. PDF keeps
the bundled Noto fonts in every theme (they cover Arabic); Word and HTML use the theme's fonts.
"""

from __future__ import annotations

from dataclasses import dataclass

Rgb = tuple[int, int, int]


@dataclass(frozen=True)
class Theme:
    id: str
    docx_font: str
    docx_size: float  # pt
    html_font: str
    heading: Rgb  # heading and title colour
    text: Rgb
    muted: Rgb
    table: str  # "apa" (rules above/below header and at the end) · "shaded" (filled header, stripes) · "line"
    accent: Rgb  # shaded header fill (corporate)
    stripe: Rgb  # alternate row fill (corporate)
    coloured_checks: bool  # green/amber/red marks, or greys only


THEMES: dict[str, Theme] = {
    "apa": Theme(
        id="apa",
        docx_font="Times New Roman",
        docx_size=12,
        html_font='"Times New Roman", Times, "Noto Serif", "Noto Naskh Arabic", serif',
        heading=(0, 0, 0),
        text=(0, 0, 0),
        muted=(64, 64, 64),
        table="apa",
        accent=(0, 0, 0),
        stripe=(255, 255, 255),
        coloured_checks=True,
    ),
    "corporate": Theme(
        id="corporate",
        docx_font="Calibri",
        docx_size=11,
        html_font='"Segoe UI", "Noto Sans", "Noto Sans Arabic", Arial, sans-serif',
        heading=(31, 111, 178),
        text=(31, 35, 40),
        muted=(87, 96, 106),
        table="shaded",
        accent=(31, 111, 178),
        stripe=(242, 246, 250),
        coloured_checks=True,
    ),
    "minimal": Theme(
        id="minimal",
        docx_font="Calibri",
        docx_size=10.5,
        html_font='"Segoe UI", "Noto Sans", "Noto Sans Arabic", Arial, sans-serif',
        heading=(64, 64, 64),
        text=(31, 35, 40),
        muted=(110, 110, 110),
        table="line",
        accent=(64, 64, 64),
        stripe=(255, 255, 255),
        coloured_checks=False,
    ),
}
DEFAULT = "apa"


def get(theme_id: str | None) -> Theme:
    if theme_id and theme_id not in THEMES:
        raise ValueError(f"Unknown report theme '{theme_id}'")
    return THEMES[theme_id or DEFAULT]


def hex_of(rgb: Rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def css(theme: Theme) -> str:
    """Theme rules appended after report.css."""
    h, t, m = hex_of(theme.heading), hex_of(theme.text), hex_of(theme.muted)
    rules = [
        f"body{{font-family:{theme.html_font};color:{t}}}",
        f"h1,h2,h1.title{{color:{h}}}",
        f"p.subtitle,.muted,.note{{color:{m}}}",
    ]
    if theme.id == "apa":
        rules.append("h1{border-bottom:none}p.technical{font-family:inherit}")
    if theme.table == "shaded":
        a, s = hex_of(theme.accent), hex_of(theme.stripe)
        rules.append(
            f"thead th{{background:{a};color:#fff;border-top:none;border-bottom:none}}"
            f"tbody tr:nth-child(even) td{{background:{s}}}"
            f"tbody tr:last-child td{{border-bottom:1px solid {a}}}h1{{border-bottom-color:{a}}}"
        )
    elif theme.table == "line":
        rules.append(
            f"thead th{{border-top:none;border-bottom:1px solid {m}}}"
            "tbody tr:last-child td{border-bottom:none}h1{border-bottom:none}"
        )
    return "".join(rules)
