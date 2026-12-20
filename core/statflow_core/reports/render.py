"""Write a report :class:`Document` as HTML (self-contained), Word (python-docx) or PDF (fpdf2 + HarfBuzz)."""

from __future__ import annotations

import base64
import html
import io
import re
from pathlib import Path

from statflow_core.reports import themes
from statflow_core.reports.document import Block, Document
from statflow_core.reports.themes import Theme

FORMATS = {
    "html": "text/html",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}
FONTS = Path(__file__).parent / "fonts"
STATUS_MARK = {"green": "✓", "amber": "!", "red": "✗", "grey": "–"}
ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


def has_arabic(text: str) -> bool:
    return bool(ARABIC.search(text))


STATUS_COLOR = {"green": "#009E73", "amber": "#E69F00", "red": "#D55E00", "grey": "#777777"}
STATUS_GREY = {"green": "#404040", "amber": "#606060", "red": "#202020", "grey": "#777777"}


def _status_color(status: str, theme: Theme) -> str:
    return (STATUS_COLOR if theme.coloured_checks else STATUS_GREY).get(status, "#777777")


def render(doc: Document, fmt: str, theme: str | None = None) -> bytes:
    t = themes.get(theme)
    if fmt == "html":
        return to_html(doc, t).encode("utf-8")
    if fmt == "docx":
        return to_docx(doc, t)
    if fmt == "pdf":
        return to_pdf(doc, t)
    raise ValueError(f"Unknown report format '{fmt}'")


# ----------------------------------------------------------------------------- HTML
CSS = (Path(__file__).parent / "report.css").read_text(encoding="utf-8")


def _is_number(text: str) -> bool:
    t = text.replace("< ", "").replace("> ", "").replace("%", "").replace("−", "-").strip()
    try:
        float(t if not t.startswith(".") and not t.startswith("-.") else t.replace(".", "0.", 1))
        return True
    except ValueError:
        return False


def _html_block(b: Block, theme: Theme) -> str:
    e = html.escape
    if b.kind == "heading":
        return f"<h{b.level + 0}>{e(b.text)}</h{b.level}>"
    if b.kind == "paragraph":
        return f'<p dir="auto" class="{b.style}">{e(b.text)}</p>'
    if b.kind == "bullets":
        head = f'<p class="{b.style}"><b>{e(b.text)}</b></p>' if b.text else ""
        return (
            head
            + f'<ul class="{b.style}">'
            + "".join(f'<li dir="auto">{e(i)}</li>' for i in b.items)
            + "</ul>"
        )
    if b.kind == "table":
        head = "".join(f"<th>{e(h)}</th>" for h in b.headers)
        body = "".join(
            "<tr>"
            + "".join(f'<td class="{"num" if _is_number(c) else ""}">{e(c)}</td>' for c in row)
            + "</tr>"
            for row in b.rows
        )
        note = f'<p class="note">{e(b.note)}</p>' if b.note else ""
        return (
            f"<table><caption>{f'<b>{e(b.label)}</b><br>' if b.label else ''}<i>{e(b.text)}</i></caption>"
            f"<thead><tr>{head}</tr></thead>"
            f"<tbody>{body}</tbody></table>{note}"
        )
    if b.kind == "image":
        data = base64.b64encode(b.image).decode()
        img = f'<img alt="{e(b.text)}" src="data:image/png;base64,{data}">'
        if not b.label:
            return img
        return f"<figure><figcaption><b>{e(b.label)}</b><br><i>{e(b.text)}</i></figcaption>{img}</figure>"
    if b.kind == "check":
        color = _status_color(b.status, theme)
        return (
            f'<p dir="auto" class="check"><b style="color:{color}">{STATUS_MARK.get(b.status, "")}</b> '
            f'<span style="color:{color}">{e(b.note)}</span> — {e(b.text)}</p>'
        )
    return ""


def to_html(doc: Document, theme: Theme | None = None) -> str:
    theme = theme or themes.get(None)
    direction = "rtl" if doc.rtl else "ltr"
    parts = [
        "<!DOCTYPE html>",
        f'<html lang="{doc.language}" dir="{direction}"><head><meta charset="utf-8">',
        f"<title>{html.escape(doc.title)}</title><style>{CSS}{themes.css(theme)}</style></head><body>",
        f'<h1 class="title">{html.escape(doc.title)}</h1>',
        f'<p class="subtitle">{html.escape((doc.author + " · " if doc.author else "") + doc.subtitle)}</p>',
        *(_html_block(b, theme) for b in doc.blocks),
        "</body></html>",
    ]
    return "\n".join(parts)


# ----------------------------------------------------------------------------- Word
def _border(cell: object, **edges: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc_pr = cell._tc.get_or_add_tcPr()  # type: ignore[attr-defined]
    borders = OxmlElement("w:tcBorders")
    for edge, size in edges.items():
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), size)
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tc_pr.append(borders)


def _shade(cell: object, fill: str) -> None:
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)  # type: ignore[attr-defined]


def _rtl(paragraph: object) -> None:
    from docx.oxml import OxmlElement

    p_pr = paragraph._p.get_or_add_pPr()  # type: ignore[attr-defined]
    p_pr.append(OxmlElement("w:bidi"))
    for run in paragraph.runs:  # type: ignore[attr-defined]
        run._r.get_or_add_rPr().append(OxmlElement("w:rtl"))


def to_docx(doc: Document, theme: Theme | None = None) -> bytes:
    from docx import Document as Docx
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor

    theme = theme or themes.get(None)
    d = Docx()
    normal = d.styles["Normal"]
    normal.font.name = theme.docx_font
    normal.font.size = Pt(theme.docx_size)
    normal.font.color.rgb = RGBColor(*theme.text)
    for name in ("Title", "Heading 1", "Heading 2", "Heading 3"):
        style = d.styles[name]
        style.font.name = theme.docx_font
        style.font.color.rgb = RGBColor(*theme.heading)
    d.core_properties.title = doc.title
    d.core_properties.author = doc.author or "StatFlow Studio"
    paragraphs = []
    paragraphs.append(d.add_heading(doc.title, 0))
    sub = d.add_paragraph()
    run = sub.add_run((doc.author + " · " if doc.author else "") + doc.subtitle)
    run.italic = True
    paragraphs.append(sub)
    for b in doc.blocks:
        if b.kind == "heading":
            paragraphs.append(d.add_heading(b.text, b.level))
        elif b.kind == "paragraph":
            p = d.add_paragraph()
            r = p.add_run(b.text)
            r.bold = b.style == "answer"
            r.italic = b.style in ("technical", "muted")
            paragraphs.append(p)
        elif b.kind == "bullets":
            if b.text:
                p = d.add_paragraph()
                p.add_run(b.text).bold = True
                paragraphs.append(p)
            for item in b.items:
                style = None if b.style in ("references", "steps") else "List Bullet"
                p = d.add_paragraph(item, style=style)
                if b.style == "references":
                    p.paragraph_format.left_indent = Inches(0.5)
                    p.paragraph_format.first_line_indent = Inches(-0.5)
                paragraphs.append(p)
        elif b.kind == "table":
            if b.label:
                lab = d.add_paragraph()
                lab.add_run(b.label).bold = True
                paragraphs.append(lab)
            cap = d.add_paragraph()
            cap.add_run(b.text).italic = True
            paragraphs.append(cap)
            table = d.add_table(rows=1 + len(b.rows), cols=len(b.headers))
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            accent = themes.hex_of(theme.accent).lstrip("#").upper()
            for j, h in enumerate(b.headers):
                c = table.cell(0, j)
                c.text = h
                head = c.paragraphs[0].runs[0]
                head.bold = True
                if theme.table == "apa":
                    _border(c, top="12", bottom="6")
                elif theme.table == "shaded":
                    _shade(c, accent)
                    head.font.color.rgb = RGBColor(255, 255, 255)
                else:
                    _border(c, bottom="6")
            for i, row in enumerate(b.rows, 1):
                for j, value in enumerate(row):
                    c = table.cell(i, j)
                    c.text = value
                    if _is_number(value):
                        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    if theme.table == "apa" and i == len(b.rows):
                        _border(c, bottom="12")
                    if theme.table == "shaded" and i % 2 == 0:
                        _shade(c, themes.hex_of(theme.stripe).lstrip("#").upper())
            for row in table.rows:
                for c in row.cells:
                    for p in c.paragraphs:
                        for r in p.runs:
                            r.font.size = Pt(9.5)
            if b.note:
                note = d.add_paragraph()
                note.add_run(b.note).font.size = Pt(9)
                paragraphs.append(note)
        elif b.kind == "image":
            if b.label:
                lab = d.add_paragraph()
                lab.add_run(b.label).bold = True
                cap = d.add_paragraph()
                cap.add_run(b.text).italic = True
                paragraphs += [lab, cap]
            d.add_picture(io.BytesIO(b.image), width=Inches(6))
        elif b.kind == "check":
            p = d.add_paragraph()
            mark = p.add_run(f"{STATUS_MARK.get(b.status, '')} {b.note} — ")
            mark.bold = True
            mark.font.color.rgb = RGBColor.from_string(_status_color(b.status, theme).lstrip("#").upper())
            p.add_run(b.text)
            paragraphs.append(p)
    if doc.rtl:
        for p in paragraphs:
            if has_arabic(p.text):
                _rtl(p)
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


# ----------------------------------------------------------------------------- PDF
def to_pdf(doc: Document, theme: Theme | None = None) -> bytes:
    from fpdf import FPDF
    from fpdf.fonts import FontFace

    theme = theme or themes.get(None)

    pdf = FPDF(format="A4")
    pdf.set_margins(20, 18, 20)
    pdf.set_auto_page_break(True, 18)
    pdf.add_font("Noto", "", str(FONTS / "NotoSans-Regular.ttf"))
    pdf.add_font("Noto", "B", str(FONTS / "NotoSans-Bold.ttf"))
    pdf.add_font("Noto", "I", str(FONTS / "NotoSans-Italic.ttf"))
    pdf.add_font("NotoArabic", "", str(FONTS / "NotoSansArabic-Regular.ttf"))
    pdf.add_font("NotoArabic", "B", str(FONTS / "NotoSansArabic-Bold.ttf"))
    pdf.add_font("NotoArabic", "I", str(FONTS / "NotoSansArabic-Regular.ttf"))
    main = "NotoArabic" if doc.rtl else "Noto"
    pdf.set_fallback_fonts(["NotoArabic", "Noto"])
    pdf.set_text_shaping(True)
    pdf.set_title(doc.title)
    pdf.set_author(doc.author or "StatFlow Studio")
    pdf.add_page()
    align = "L"
    width = pdf.epw

    def text(
        t: str,
        size: float = 10.5,
        style: str = "",
        color: tuple[int, int, int] | None = None,
        gap: float = 2,
    ) -> None:
        arabic = has_arabic(t)
        pdf.set_font("NotoArabic" if arabic else "Noto", style, size)
        pdf.set_text_color(*(color or theme.text))
        pdf.multi_cell(width, size * 0.5, t, align="R" if arabic else "L", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(gap)

    text(doc.title, 20, "B", theme.heading, gap=1)
    text((doc.author + " · " if doc.author else "") + doc.subtitle, 9.5, "I", theme.muted, gap=4)
    for b in doc.blocks:
        if b.kind == "heading":
            if b.level == 1:
                pdf.ln(3)
            text(b.text, 15 if b.level == 1 else 12, "B", theme.heading, gap=1.5)
        elif b.kind == "paragraph":
            style = "B" if b.style == "answer" else "I" if b.style in ("technical", "muted") else ""
            text(b.text, 10.5, style, theme.muted if b.style == "muted" else theme.text)
        elif b.kind == "bullets":
            if b.text:
                text(b.text, 10.5, "B", gap=0.5)
            for item in b.items:
                prefix = "" if b.style in ("references", "steps") else "• "
                text(prefix + item, 9.5 if b.style == "references" else 10.5, gap=0.8)
            pdf.ln(1.5)
        elif b.kind == "table":
            if b.label:
                text(b.label, 10, "B", gap=0.2)
            text(b.text, 10, "I", gap=0.5)
            pdf.set_font(main, "", 8.5)
            pdf.set_text_color(*theme.text)
            shaded = theme.table == "shaded"
            layout = {"shaded": "NONE", "apa": "HORIZONTAL_LINES"}.get(theme.table, "SINGLE_TOP_LINE")
            with pdf.table(
                borders_layout=layout,
                headings_style=FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=theme.accent)
                if shaded
                else FontFace(emphasis="BOLD"),
                cell_fill_color=theme.stripe if shaded else None,
                cell_fill_mode="ROWS" if shaded else "NONE",
                line_height=4.6,
                text_align=align if not b.rows else tuple("R" if _is_number(c) else align for c in b.rows[0]),
                width=min(width, 28 * len(b.headers)) if len(b.headers) <= 6 else width,
                align="C",
            ) as table:
                table.row(b.headers)
                for r in b.rows:
                    table.row(r)
            if b.note:
                text(b.note, 8.5, "I", theme.muted, gap=1)
            pdf.ln(2)
        elif b.kind == "image":
            if b.label:
                text(b.label, 10, "B", gap=0.2)
                text(b.text, 10, "I", gap=0.5)
            pdf.image(io.BytesIO(b.image), w=min(width, 160), x=pdf.l_margin + (width - min(width, 160)) / 2)
            pdf.ln(3)
        elif b.kind == "check":
            color = _status_color(b.status, theme).lstrip("#")
            rgb = (int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16))
            text(
                f"{b.note} — {b.text}" if not has_arabic(b.note) else b.text + f" ({b.note})",
                9.5,
                "",
                rgb,
                gap=0.6,
            )
    return bytes(pdf.output())
