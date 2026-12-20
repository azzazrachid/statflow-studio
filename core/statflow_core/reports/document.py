"""Build a report document (summary, data, results, methods, references, appendix) from executed nodes.

The document is a list of format-neutral blocks; ``render.py`` writes it as HTML, Word or PDF (ADR 0016).
Every number in it comes from a node's output — the builder only arranges and formats them.
"""

from __future__ import annotations

import base64
import platform
from dataclasses import dataclass, field
from datetime import date
from importlib import metadata
from pathlib import Path
from typing import Any

import pandas as pd

from statflow_core import __version__
from statflow_core.graph.executor import topological_order
from statflow_core.graph.model import Workflow
from statflow_core.nodes.registry import NodeRegistry, get_registry
from statflow_core.stats import apa
from statflow_core.stats.report import Report

LEVELS = ("beginner", "standard", "expert")

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "summary": "Key findings",
        "data": "Data",
        "preparation": "Preparation steps",
        "results": "Results",
        "methods": "Methods",
        "references": "References",
        "appendix": "Appendix: workflow steps",
        "checks": "Checks",
        "rows": "{rows} rows and {cols} variables",
        "generated": "Generated with StatFlow Studio {v} on {d}",
        "green": "OK",
        "amber": "Caution",
        "red": "Problem",
        "grey": "Not checkable",
        "warnings": "Notes",
        "chart_missing": "(The chart is shown in StatFlow Studio.)",
        "by": "Author",
        "no_results": "No results yet: run the workflow first.",
        "software": (
            "Analyses were carried out in StatFlow Studio {v} (StatFlow Studio contributors, 2026), which runs Python {py} "
            "with pandas {pandas}, SciPy {scipy} and statsmodels {statsmodels}. Each result below states the exact test "
            "and its assumption checks."
        ),
        "alpha": "Statistical significance was set at α = .05 (two-sided unless stated otherwise).",
        "methods_used": "Methods used: {methods}.",
    },
    "fr": {
        "summary": "Principaux résultats",
        "data": "Données",
        "preparation": "Étapes de préparation",
        "results": "Résultats",
        "methods": "Méthodes",
        "references": "Références",
        "appendix": "Annexe : étapes du workflow",
        "checks": "Vérifications",
        "rows": "{rows} lignes et {cols} variables",
        "generated": "Produit avec StatFlow Studio {v} le {d}",
        "green": "OK",
        "amber": "Attention",
        "red": "Problème",
        "grey": "Non vérifiable",
        "warnings": "Remarques",
        "chart_missing": "(Le graphique est affiché dans StatFlow Studio.)",
        "by": "Auteur",
        "no_results": "Pas encore de résultats : exécutez d'abord le workflow.",
        "software": (
            "Les analyses ont été réalisées avec StatFlow Studio {v} (StatFlow Studio contributors, 2026), qui utilise "
            "Python {py} avec pandas {pandas}, SciPy {scipy} et statsmodels {statsmodels}. Chaque résultat indique le test "
            "exact et ses vérifications."
        ),
        "alpha": "Le seuil de signification est α = 0,05 (bilatéral sauf mention contraire).",
        "methods_used": "Méthodes utilisées : {methods}.",
    },
    "ar": {
        "summary": "أهم النتائج",
        "data": "البيانات",
        "preparation": "خطوات التحضير",
        "results": "النتائج",
        "methods": "المنهجية",
        "references": "المراجع",
        "appendix": "ملحق: خطوات سير العمل",
        "checks": "التحققات",
        "rows": "{rows} صفاً و{cols} متغيراً",
        "generated": "أُنشئ باستخدام StatFlow Studio {v} بتاريخ {d}",
        "green": "سليم",
        "amber": "تنبيه",
        "red": "مشكلة",
        "grey": "غير قابل للتحقق",
        "warnings": "ملاحظات",
        "chart_missing": "(يظهر الرسم في StatFlow Studio.)",
        "by": "المؤلف",
        "no_results": "لا توجد نتائج بعد: شغّل سير العمل أولاً.",
        "software": (
            "أُجريت التحليلات باستخدام StatFlow Studio {v} (StatFlow Studio contributors, 2026) الذي يعمل بلغة Python {py} "
            "مع pandas {pandas} وSciPy {scipy} وstatsmodels {statsmodels}. تذكر كل نتيجة الاختبار المستخدم وتحققاته."
        ),
        "alpha": "حُدد مستوى الدلالة عند α = 0.05 (ثنائي الاتجاه ما لم يُذكر غير ذلك).",
        "methods_used": "الطرق المستخدمة: {methods}.",
    },
}

SOFTWARE_REFERENCES = [
    "Harris, C. R., Millman, K. J., van der Walt, S. J., et al. (2020). Array programming with NumPy. Nature, 585, 357–362.",
    "McKinney, W. (2010). Data structures for statistical computing in Python. In Proceedings of the 9th Python in Science Conference (pp. 56–61).",
    "Seabold, S., & Perktold, J. (2010). statsmodels: Econometric and statistical modeling with Python. In Proceedings of the 9th Python in Science Conference (pp. 92–96).",
    "StatFlow Studio contributors. (2026). StatFlow Studio: AI-guided visual workflows for reproducible data analysis (Version {v}) [Computer software]. https://github.com/azzazrachid/statflow-studio",
    "Virtanen, P., Gommers, R., Oliphant, T. E., et al. (2020). SciPy 1.0: Fundamental algorithms for scientific computing in Python. Nature Methods, 17, 261–272.",
]


@dataclass
class Block:
    kind: str  # heading | paragraph | bullets | table | image | check
    text: str = ""
    level: int = 2
    style: str = ""  # answer | technical | muted
    items: list[str] = field(default_factory=list)
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    note: str = ""
    image: bytes = b""
    status: str = ""
    label: str = ""  # "Table 1", "Figure 2" (APA numbering)


@dataclass
class Document:
    title: str
    subtitle: str
    author: str
    language: str
    blocks: list[Block] = field(default_factory=list)

    @property
    def rtl(self) -> bool:
        return self.language == "ar"


# ----------------------------------------------------------------------------- formatting
def cell(value: Any, fmt: str) -> str:
    """Same formats as the result view (ReportView.formatValue)."""
    if value is None or value == "" or (isinstance(value, float) and pd.isna(value)):
        return "—"
    if fmt == "text" or not isinstance(value, int | float) or isinstance(value, bool):
        return str(value)
    v = float(value)
    if fmt == "int":
        return str(int(v)) if v.is_integer() else f"{v:.1f}"
    if fmt == "df":
        return apa.df_text(v)
    if fmt == "p":
        return "< .001" if v < 0.001 else "> .999" if v >= 0.9995 else apa.bounded(v, 3)
    if fmt == "bounded":
        return apa.bounded(v, 2)
    if fmt == "pct":
        return f"{v * 100:.1f}%"
    if fmt in ("num3", "num4"):
        return f"{v:.{fmt[-1]}f}"
    return f"{v:.2e}" if abs(v) >= 1e6 else f"{v:.2f}"


def _versions() -> dict[str, str]:
    def v(name: str) -> str:
        try:
            return metadata.version(name)
        except metadata.PackageNotFoundError:
            return "?"

    return {
        "py": platform.python_version(),
        "pandas": v("pandas"),
        "scipy": v("scipy"),
        "statsmodels": v("statsmodels"),
    }


def _param_summary(manifest: Any, params: dict[str, Any]) -> str:
    parts = []
    for spec in manifest.parameters:
        value = params.get(spec["id"])
        if value in (None, "", [], spec.get("default")):
            continue
        if spec["type"] == "file":
            value = Path(str(value).replace("sample://", "")).name
        if isinstance(value, list):
            value = ", ".join(map(str, value))
        parts.append(f"{spec['label']}: {value}")
    return "; ".join(parts)


# ----------------------------------------------------------------------------- builder
SECTION_KINDS = (
    "summary",
    "intro",
    "data",
    "methods",
    "results",
    "discussion",
    "references",
    "appendix",
    "text",
)
PARTS = ("answer", "explanation", "technical", "tables", "charts", "checks", "warnings")
SECTION_TITLES: dict[str, dict[str, str]] = {
    "en": {"intro": "Introduction", "discussion": "Discussion"},
    "fr": {"intro": "Introduction", "discussion": "Discussion"},
    "ar": {"intro": "المقدمة", "discussion": "المناقشة"},
}


def default_outline() -> dict[str, Any]:
    """The report without a user outline: the same sections, in the same order, as before Stage 6."""
    return {
        "sections": [
            {"kind": k, "items": [{"type": "auto"}]}
            for k in ("summary", "data", "results", "methods", "references", "appendix")
        ]
    }


def build_document(
    workflow: Workflow | dict[str, Any],
    results: dict[str, Any],
    *,
    title: str = "Analysis report",
    author: str = "",
    language: str = "en",
    level: str = "standard",
    charts: dict[str, list[str]] | None = None,
    registry: NodeRegistry | None = None,
    outline: dict[str, Any] | None = None,
    script: dict[str, str] | None = None,
    project_dir: Path | None = None,
    diagram: bool = True,
    debates: list[dict[str, Any]] | None = None,
) -> Document:
    """Arrange executed results into a report. ``outline`` (Report tab) orders sections and adds the
    author's text; ``script`` ({name, sha256}) is cited in the reproducibility appendix; ``debates`` (the
    multi-agent debates the user kept) are reproduced in the appendix."""
    from statflow_core.reports import debates as deb
    from statflow_core.reports import reproducibility as rep

    wf = workflow if isinstance(workflow, Workflow) else Workflow.model_validate(workflow)
    registry = registry or get_registry()
    lang = language if language in TEXT else "en"
    t = TEXT[lang]
    charts = charts or {}
    level = level if level in LEVELS else "standard"
    doc = Document(title, t["generated"].format(v=__version__, d=date.today().isoformat()), author, lang)
    order = topological_order(wf)
    nodes = {n.id: n for n in wf.nodes}
    labels = {
        nid: nodes[nid].label
        or (registry.get(nodes[nid].type).data["name"] if nodes[nid].type in registry else nid)
        for nid in order
    }

    reports: dict[str, Report] = {}
    readers, preparation, visuals = [], [], []
    for nid in order:
        res = results.get(nid)
        if res is None or res.status not in ("done", "cached") or nodes[nid].type not in registry:
            continue
        manifest = registry.get(nodes[nid].type)
        category = manifest.data["category"]
        report = next((v for v in res.outputs.values() if isinstance(v, Report)), None)
        if report is not None:
            reports[nid] = report
        elif "chart" in res.outputs:
            visuals.append(nid)
        elif not manifest.inputs:
            readers.append(nid)
        elif category in ("prep", "survey"):
            preparation.append(nid)

    if not reports and not visuals:
        doc.blocks.append(Block("paragraph", t["no_results"], style="muted"))
        return doc

    counters = {"table": 0, "figure": 0}
    ai_sections: list[str] = []

    def table_block(tbl: Any) -> Block:
        counters["table"] += 1
        return Block(
            "table",
            tbl.title,
            headers=[label for _, label, _ in tbl.columns],
            rows=[[cell(row.get(k), f) for k, _, f in tbl.columns] for row in tbl.rows],
            note=tbl.note,
            label=rep.t(lang, "table", n=counters["table"]),
        )

    def image_block(caption: str, png: bytes) -> Block:
        counters["figure"] += 1
        return Block("image", caption, image=png, label=rep.t(lang, "figure", n=counters["figure"]))

    def summary_blocks() -> list[Block]:
        answers = [r.answer for r in reports.values() if r.answer]
        return [Block("heading", t["summary"], 1), Block("bullets", items=answers)] if answers else []

    def data_blocks() -> list[Block]:
        data_items = []
        for nid in readers:
            table = next((v for v in results[nid].outputs.values() if isinstance(v, pd.DataFrame)), None)
            name = _param_summary(registry.get(nodes[nid].type), nodes[nid].params) or nodes[nid].type
            if table is not None:
                name += " — " + t["rows"].format(rows=len(table), cols=table.shape[1])
            data_items.append(name)
        prep_items = []
        for nid in preparation:
            text = results[nid].info.get("interpretation") or ""
            prep_items.append(f"{labels[nid]}: {text}".rstrip(": "))
        out: list[Block] = []
        if data_items or prep_items:
            out.append(Block("heading", t["data"], 1))
            if data_items:
                out.append(Block("bullets", items=data_items))
            if prep_items:
                out += [Block("heading", t["preparation"], 2), Block("bullets", items=prep_items)]
        return out

    def node_blocks(nid: str, parts: tuple[str, ...] = PARTS) -> list[Block]:
        out: list[Block] = []
        if nid in reports:
            report = reports[nid]
            out.append(Block("heading", nodes[nid].label or report.title, 2))
            if "answer" in parts and report.answer:
                out.append(Block("paragraph", report.answer, style="answer"))
            if "explanation" in parts and level in ("beginner", "standard") and report.explanation:
                out.append(Block("paragraph", report.explanation))
            if "technical" in parts and level in ("standard", "expert") and report.technical:
                out.append(Block("paragraph", report.technical, style="technical"))
            if "tables" in parts:
                for tbl in report.tables if level != "beginner" else report.tables[:1]:
                    out.append(table_block(tbl))
            if "charts" in parts:
                for png in charts.get(nid, []):
                    out.append(image_block(report.title, base64.b64decode(png)))
            if "checks" in parts:
                for check in report.checks:
                    out.append(
                        Block(
                            "check",
                            f"{check.label}: {check.detail}",
                            status=check.status,
                            note=t[check.status],
                        )
                    )
            if "warnings" in parts and report.warnings:
                out.append(Block("bullets", t["warnings"], items=list(report.warnings), style="muted"))
        elif nid in visuals:
            images = charts.get(nid, [])
            out.append(Block("heading", labels[nid], 2))
            if images:
                out += [image_block(labels[nid], base64.b64decode(png)) for png in images]
            else:
                out.append(Block("paragraph", t["chart_missing"], style="muted"))
        return out

    def results_blocks(items: list[dict[str, Any]]) -> list[Block]:
        out = [Block("heading", t["results"], 1)]
        for item in items:
            if item.get("type") == "auto":
                for nid in order:
                    if nid in reports or nid in visuals:
                        out += node_blocks(nid)
            elif item.get("type") == "node" and item.get("node_id") in nodes:
                parts = tuple(p for p in item.get("parts") or PARTS if p in PARTS)
                out += node_blocks(str(item["node_id"]), parts)
            elif item.get("type") == "text":
                out += text_blocks(item, t["results"])
        return out

    def methods_blocks() -> list[Block]:
        out = [Block("heading", t["methods"], 1)]
        for paragraph, items in rep.methods_paragraphs(
            wf, order, results, registry, labels, lang, _param_summary, project_dir
        ):
            out.append(Block("paragraph", paragraph))
            if items:
                out.append(Block("bullets", items=items))
        out.append(Block("paragraph", t["software"].format(v=__version__, **_versions())))
        methods = list(dict.fromkeys(r.method for r in reports.values() if r.method))
        if methods:
            out.append(Block("paragraph", t["methods_used"].format(methods="; ".join(methods))))
        if any(r.values.get("p") is not None for r in reports.values()):
            out.append(Block("paragraph", t["alpha"]))
        return out

    def references_blocks() -> list[Block]:
        refs = {c for r in reports.values() for c in r.citations} | {
            s.format(v=__version__) for s in SOFTWARE_REFERENCES
        }
        return [
            Block("heading", t["references"], 1),
            Block("bullets", items=sorted(refs, key=str.casefold), style="references"),
        ]

    def appendix_blocks() -> list[Block]:
        steps = []
        for i, nid in enumerate(order, 1):
            summary = (
                _param_summary(registry.get(nodes[nid].type), nodes[nid].params)
                if nodes[nid].type in registry
                else ""
            )
            steps.append(f"{i}. {labels[nid]}" + (f" ({summary})" if summary else ""))
        out = [Block("heading", t["appendix"], 1), Block("bullets", items=steps, style="steps")]
        if diagram:
            try:
                png = rep.workflow_diagram(wf, order, labels)
                out += [
                    Block("heading", rep.t(lang, "diagram"), 2),
                    image_block(rep.t(lang, "figure_workflow"), png),
                ]
            except Exception:  # pragma: no cover - a drawing problem must not stop the report
                pass
        rows = rep.changed_settings(wf, registry, labels)
        out.append(Block("heading", rep.t(lang, "settings"), 2))
        if rows:
            counters["table"] += 1
            out.append(
                Block(
                    "table",
                    rep.t(lang, "settings_table"),
                    headers=[rep.t(lang, "step"), rep.t(lang, "setting"), rep.t(lang, "value")],
                    rows=rows,
                    label=rep.t(lang, "table", n=counters["table"]),
                )
            )
        else:
            out.append(Block("paragraph", rep.t(lang, "no_defaults"), style="muted"))
        files = rep.data_files(wf, registry, project_dir)
        if files:
            out += [
                Block("heading", rep.t(lang, "files"), 2),
                Block(
                    "bullets",
                    items=[
                        rep.t(lang, "file_row", file=f["file"], sha=f["sha256"], size=f["size"])
                        for f in files
                    ],
                    style="steps",
                ),
            ]
        out += [Block("heading", rep.t(lang, "session"), 2), Block("paragraph", rep.session_text(lang))]
        if script:
            out += [
                Block("heading", rep.t(lang, "script"), 2),
                Block("paragraph", rep.t(lang, "script_text", name=script["name"], sha=script["sha256"])),
            ]
        kept = deb.blocks(debates or [], lang)
        if kept:
            out += kept
            if deb.has_model_messages(debates or []) and kept[0].text not in ai_sections:
                ai_sections.append(kept[0].text)
        return out

    def text_blocks(item: dict[str, Any], section: str) -> list[Block]:
        text = str(item.get("text") or "").strip()
        if not text:
            return []
        if item.get("ai"):
            if section not in ai_sections:
                ai_sections.append(section)
            if not item.get("reviewed"):
                text = rep.t(lang, "ai_draft") + text
        return [Block("paragraph", para.strip()) for para in text.split("\n\n") if para.strip()]

    outline = outline or default_outline()
    for section in outline.get("sections") or []:
        kind = section.get("kind") if section.get("kind") in SECTION_KINDS else "text"
        items = [i for i in section.get("items") or [] if isinstance(i, dict)]
        heading = str(section.get("title") or "").strip()
        texts = [i for i in items if i.get("type") == "text"]
        builders = {
            "summary": summary_blocks,
            "data": data_blocks,
            "methods": methods_blocks,
            "references": references_blocks,
            "appendix": appendix_blocks,
        }
        if kind == "results":
            blocks = results_blocks(items)
        elif kind in builders:
            blocks = builders[kind]() if any(i.get("type") == "auto" for i in items) or not texts else []
            if not blocks:
                blocks = [Block("heading", heading or t.get(kind, kind), 1)]
            for item in texts:
                blocks += text_blocks(item, heading or t.get(kind, kind))
        else:  # introduction, discussion, any section of the author's own
            name = heading or SECTION_TITLES.get(lang, SECTION_TITLES["en"]).get(kind, "")
            body = [b for item in texts for b in text_blocks(item, name)]
            blocks = [Block("heading", name, 1), *body] if name and body else body
        if heading and blocks and blocks[0].kind == "heading" and blocks[0].level == 1:
            blocks[0].text = heading
        doc.blocks += blocks
    if ai_sections:
        doc.blocks += [
            Block("heading", rep.t(lang, "ai_title"), 2),
            Block("paragraph", rep.t(lang, "ai_text", sections=", ".join(ai_sections))),
        ]
    return doc
