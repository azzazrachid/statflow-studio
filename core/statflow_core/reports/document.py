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
) -> Document:
    wf = workflow if isinstance(workflow, Workflow) else Workflow.model_validate(workflow)
    registry = registry or get_registry()
    lang = language if language in TEXT else "en"
    t = TEXT[lang]
    charts = charts or {}
    level = level if level in LEVELS else "standard"
    doc = Document(title, t["generated"].format(v=__version__, d=date.today().isoformat()), author, lang)
    order = topological_order(wf)
    nodes = {n.id: n for n in wf.nodes}

    reports: list[tuple[str, Report]] = []
    readers, preparation, visuals = [], [], []
    for nid in order:
        res = results.get(nid)
        if res is None or res.status not in ("done", "cached"):
            continue
        manifest = registry.get(nodes[nid].type)
        category = manifest.data["category"]
        report = next((v for v in res.outputs.values() if isinstance(v, Report)), None)
        if report is not None:
            reports.append((nid, report))
        elif "chart" in res.outputs:
            visuals.append(nid)
        elif not manifest.inputs:
            readers.append(nid)
        elif category in ("prep", "survey"):
            preparation.append(nid)

    blocks = doc.blocks
    if not reports and not visuals:
        blocks.append(Block("paragraph", t["no_results"], style="muted"))
        return doc

    # summary
    answers = [r.answer for _, r in reports if r.answer]
    if answers:
        blocks += [Block("heading", t["summary"], 1), Block("bullets", items=answers)]

    # data and preparation
    data_items = []
    for nid in readers:
        res = results[nid]
        table = next((v for v in res.outputs.values() if isinstance(v, pd.DataFrame)), None)
        name = _param_summary(registry.get(nodes[nid].type), nodes[nid].params) or nodes[nid].type
        if table is not None:
            name += " — " + t["rows"].format(rows=len(table), cols=table.shape[1])
        data_items.append(name)
    prep_items = []
    for nid in preparation:
        manifest = registry.get(nodes[nid].type)
        text = results[nid].info.get("interpretation") or ""
        prep_items.append(f"{nodes[nid].label or manifest.data['name']}: {text}".rstrip(": "))
    if data_items or prep_items:
        blocks.append(Block("heading", t["data"], 1))
        if data_items:
            blocks.append(Block("bullets", items=data_items))
        if prep_items:
            blocks += [Block("heading", t["preparation"], 2), Block("bullets", items=prep_items)]

    # results
    blocks.append(Block("heading", t["results"], 1))
    report_ids = {nid for nid, _ in reports}
    for nid in order:
        if nid in report_ids:
            report = next(r for i, r in reports if i == nid)
            blocks.append(Block("heading", nodes[nid].label or report.title, 2))
            if report.answer:
                blocks.append(Block("paragraph", report.answer, style="answer"))
            if level in ("beginner", "standard") and report.explanation:
                blocks.append(Block("paragraph", report.explanation))
            if level in ("standard", "expert") and report.technical:
                blocks.append(Block("paragraph", report.technical, style="technical"))
            for tbl in report.tables if level != "beginner" else report.tables[:1]:
                blocks.append(
                    Block(
                        "table",
                        tbl.title,
                        headers=[label for _, label, _ in tbl.columns],
                        rows=[[cell(row.get(k), f) for k, _, f in tbl.columns] for row in tbl.rows],
                        note=tbl.note,
                    )
                )
            for png in charts.get(nid, []):
                blocks.append(Block("image", report.title, image=base64.b64decode(png)))
            for check in report.checks:
                blocks.append(
                    Block(
                        "check", f"{check.label}: {check.detail}", status=check.status, note=t[check.status]
                    )
                )
            if report.warnings:
                blocks.append(Block("bullets", t["warnings"], items=list(report.warnings), style="muted"))
        elif nid in visuals:
            label = nodes[nid].label or registry.get(nodes[nid].type).data["name"]
            images = charts.get(nid, [])
            blocks.append(Block("heading", label, 2))
            if images:
                blocks += [Block("image", label, image=base64.b64decode(png)) for png in images]
            else:
                blocks.append(Block("paragraph", t["chart_missing"], style="muted"))

    # methods
    methods = list(dict.fromkeys(r.method for _, r in reports if r.method))
    blocks.append(Block("heading", t["methods"], 1))
    blocks.append(Block("paragraph", t["software"].format(v=__version__, **_versions())))
    if methods:
        blocks.append(Block("paragraph", t["methods_used"].format(methods="; ".join(methods))))
    if any(r.values.get("p") is not None for _, r in reports):
        blocks.append(Block("paragraph", t["alpha"]))

    # references
    refs = {c for _, r in reports for c in r.citations} | {
        s.format(v=__version__) for s in SOFTWARE_REFERENCES
    }
    blocks += [
        Block("heading", t["references"], 1),
        Block("bullets", items=sorted(refs, key=str.casefold), style="references"),
    ]

    # appendix
    steps = []
    for i, nid in enumerate(order, 1):
        manifest = registry.get(nodes[nid].type)
        summary = _param_summary(manifest, nodes[nid].params)
        steps.append(
            f"{i}. {nodes[nid].label or manifest.data['name']}" + (f" ({summary})" if summary else "")
        )
    blocks += [Block("heading", t["appendix"], 1), Block("bullets", items=steps, style="steps")]
    return doc
