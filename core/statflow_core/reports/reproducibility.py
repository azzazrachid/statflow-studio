# ruff: noqa: E501  (translated report sentences read better on one line)
"""Automatic methods section and reproducibility appendix (brief §8), built only from the workflow and
its run: file fingerprints, rows before and after each step, options, checks, versions.

Nothing here is written by a model; the sentences are templates filled with values from the run.
"""

from __future__ import annotations

import hashlib
import io
import platform
from datetime import date
from importlib import metadata
from pathlib import Path
from typing import Any

import pandas as pd

from statflow_core import __version__
from statflow_core.graph.executor import resolve_file
from statflow_core.graph.model import Workflow
from statflow_core.nodes.registry import NodeRegistry
from statflow_core.stats.report import Report

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "source": "The data came from {file} ({rows} rows, {cols} variables; SHA-256 {sha}).",
        "source_nofile": "The data came from {name} ({rows} rows, {cols} variables).",
        "prep_intro": "The data were prepared in {n} steps:",
        "prep_step": "{label}{params}: {rows_before} → {rows_after} rows, {cols_before} → {cols_after} variables.",
        "analysis": "{label}: {method}{params}.",
        "analyses_intro": "Analyses:",
        "checks": "Assumption checks for {label}: {items}.",
        "corrections": "p-values were adjusted for multiple testing ({items}).",
        "diagram": "Workflow diagram",
        "figure_workflow": "The analysis workflow, from the data to the results",
        "settings": "Settings of each step",
        "settings_table": "Settings that differ from the defaults",
        "step": "Step",
        "setting": "Setting",
        "value": "Value",
        "session": "Session",
        "session_items": "StatFlow Studio {v}; Python {py}; {packages}; {os}; report produced on {d}.",
        "files": "Data files",
        "file_row": "{file}: SHA-256 {sha}, {size} bytes",
        "script": "Script",
        "script_text": "The exported Python script {name} (SHA-256 {sha}) reproduces every step; run it with the data files listed above next to it.",
        "ai_title": "Use of AI assistance",
        "ai_text": "Parts of this report were drafted with AI assistance and reviewed by the author, who remains responsible for the text: {sections}. All numbers come from the analyses, not from the AI.",
        "ai_draft": "[AI draft — not yet reviewed by the author] ",
        "table": "Table {n}",
        "figure": "Figure {n}",
        "no_defaults": "All steps use their default settings.",
    },
    "fr": {
        "source": "Les données proviennent de {file} ({rows} lignes, {cols} variables ; SHA-256 {sha}).",
        "source_nofile": "Les données proviennent de {name} ({rows} lignes, {cols} variables).",
        "prep_intro": "Les données ont été préparées en {n} étapes :",
        "prep_step": "{label}{params} : {rows_before} → {rows_after} lignes, {cols_before} → {cols_after} variables.",
        "analysis": "{label} : {method}{params}.",
        "analyses_intro": "Analyses :",
        "checks": "Vérifications des conditions pour {label} : {items}.",
        "corrections": "Les valeurs p ont été corrigées pour tests multiples ({items}).",
        "diagram": "Schéma du workflow",
        "figure_workflow": "Le workflow d'analyse, des données aux résultats",
        "settings": "Réglages de chaque étape",
        "settings_table": "Réglages différents des valeurs par défaut",
        "step": "Étape",
        "setting": "Réglage",
        "value": "Valeur",
        "session": "Session",
        "session_items": "StatFlow Studio {v} ; Python {py} ; {packages} ; {os} ; rapport produit le {d}.",
        "files": "Fichiers de données",
        "file_row": "{file} : SHA-256 {sha}, {size} octets",
        "script": "Script",
        "script_text": "Le script Python exporté {name} (SHA-256 {sha}) reproduit chaque étape ; exécutez-le avec les fichiers de données ci-dessus placés à côté.",
        "ai_title": "Recours à l'assistance de l'IA",
        "ai_text": "Certaines parties de ce rapport ont été rédigées avec l'aide de l'IA et relues par l'auteur, qui reste responsable du texte : {sections}. Tous les nombres proviennent des analyses, pas de l'IA.",
        "ai_draft": "[Brouillon IA — pas encore relu par l'auteur] ",
        "table": "Tableau {n}",
        "figure": "Figure {n}",
        "no_defaults": "Toutes les étapes utilisent leurs réglages par défaut.",
    },
    "ar": {
        "source": "مصدر البيانات {file} ({rows} صفًا، {cols} متغيرًا؛ SHA-256 {sha}).",
        "source_nofile": "مصدر البيانات {name} ({rows} صفًا، {cols} متغيرًا).",
        "prep_intro": "حُضّرت البيانات في {n} خطوات:",
        "prep_step": "{label}{params}: {rows_before} ← {rows_after} صفًا، {cols_before} ← {cols_after} متغيرًا.",
        "analysis": "{label}: {method}{params}.",
        "analyses_intro": "التحليلات:",
        "checks": "فحوص الشروط لـ {label}: {items}.",
        "corrections": "صُحّحت قيم p للاختبارات المتعددة ({items}).",
        "diagram": "مخطط سير العمل",
        "figure_workflow": "سير عمل التحليل، من البيانات إلى النتائج",
        "settings": "إعدادات كل خطوة",
        "settings_table": "الإعدادات المختلفة عن القيم الافتراضية",
        "step": "الخطوة",
        "setting": "الإعداد",
        "value": "القيمة",
        "session": "الجلسة",
        "session_items": "StatFlow Studio {v}؛ Python {py}؛ {packages}؛ {os}؛ أُنتج التقرير في {d}.",
        "files": "ملفات البيانات",
        "file_row": "{file}: SHA-256 {sha}، {size} بايت",
        "script": "البرنامج النصي",
        "script_text": "يعيد برنامج Python المصدَّر {name} (SHA-256 {sha}) كل خطوة؛ شغّله مع ملفات البيانات المذكورة أعلاه بجانبه.",
        "ai_title": "استخدام مساعدة الذكاء الاصطناعي",
        "ai_text": "صيغت أجزاء من هذا التقرير بمساعدة الذكاء الاصطناعي وراجعها المؤلف الذي يبقى مسؤولًا عن النص: {sections}. كل الأرقام من التحليلات لا من الذكاء الاصطناعي.",
        "ai_draft": "[مسودة ذكاء اصطناعي — لم يراجعها المؤلف بعد] ",
        "table": "الجدول {n}",
        "figure": "الشكل {n}",
        "no_defaults": "كل الخطوات تستخدم إعداداتها الافتراضية.",
    },
}
PACKAGES = ("pandas", "numpy", "scipy", "statsmodels", "scikit-learn")


def t(lang: str, key: str, **kw: Any) -> str:
    return TEXT.get(lang, TEXT["en"]).get(key, TEXT["en"][key]).format(**kw)


def _version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "?"


def _table(res: Any) -> pd.DataFrame | None:
    if res is None or res.status not in ("done", "cached"):
        return None
    return next((v for v in res.outputs.values() if isinstance(v, pd.DataFrame)), None)


def _report(res: Any) -> Report | None:
    if res is None or res.status not in ("done", "cached"):
        return None
    return next((v for v in res.outputs.values() if isinstance(v, Report)), None)


def data_files(wf: Workflow, registry: NodeRegistry, project_dir: Path | None = None) -> list[dict[str, Any]]:
    """Every file a reader uses: name, SHA-256 of the content and size (dataset fingerprints)."""
    out = []
    for n in wf.nodes:
        if n.type not in registry:
            continue
        for spec in registry.get(n.type).parameters:
            if spec["type"] != "file" or not n.params.get(spec["id"]):
                continue
            value = str(n.params[spec["id"]])
            try:
                path = resolve_file(value, project_dir)
                data = path.read_bytes()
            except OSError:
                continue
            out.append(
                {
                    "node": n.id,
                    "file": Path(value.replace("sample://", "")).name,
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "size": len(data),
                }
            )
    return out


def changed_settings(wf: Workflow, registry: NodeRegistry, labels: dict[str, str]) -> list[list[str]]:
    rows = []
    for n in wf.nodes:
        if n.type not in registry:
            continue
        for spec in registry.get(n.type).parameters:
            value = n.params.get(spec["id"])
            if value in (None, "", []) or value == spec.get("default"):
                continue
            if spec["type"] == "file":
                value = Path(str(value).replace("sample://", "")).name
            if isinstance(value, list):
                value = ", ".join(map(str, value))
            rows.append([labels.get(n.id, n.id), str(spec.get("label") or spec["id"]), str(value)])
    return rows


def methods_paragraphs(
    wf: Workflow,
    order: list[str],
    results: dict[str, Any],
    registry: NodeRegistry,
    labels: dict[str, str],
    lang: str,
    summary: Any,
    project_dir: Path | None = None,
) -> list[tuple[str, list[str]]]:
    """(paragraph, bullet items) pairs for the methods section, in workflow order."""
    nodes = {n.id: n for n in wf.nodes}
    files = {f["node"]: f for f in data_files(wf, registry, project_dir)}
    parents: dict[str, list[str]] = {}
    for e in wf.edges:
        parents.setdefault(e.target, []).append(e.source)
    out: list[tuple[str, list[str]]] = []
    prep: list[str] = []
    analyses: list[str] = []
    checks: list[str] = []
    corrections: list[str] = []
    for nid in order:
        if nodes[nid].type not in registry:
            continue
        manifest = registry.get(nodes[nid].type)
        res = results.get(nid)
        table = _table(res)
        category = manifest.data["category"]
        params = summary(manifest, nodes[nid].params)
        params_text = f" ({params})" if params else ""
        if not manifest.inputs and table is not None:
            f = files.get(nid)
            out.append(
                (
                    t(
                        lang,
                        "source",
                        file=f["file"],
                        rows=len(table),
                        cols=table.shape[1],
                        sha=f["sha256"][:16],
                    )
                    if f
                    else t(
                        lang, "source_nofile", name=labels.get(nid, nid), rows=len(table), cols=table.shape[1]
                    ),
                    [],
                )
            )
        elif category in ("prep", "survey") and table is not None and _report(res) is None:
            before = next(
                (x for x in (_table(results.get(p)) for p in parents.get(nid, [])) if x is not None), None
            )
            if before is not None:
                prep.append(
                    t(
                        lang,
                        "prep_step",
                        label=labels.get(nid, nid),
                        params=params_text,
                        rows_before=len(before),
                        rows_after=len(table),
                        cols_before=before.shape[1],
                        cols_after=table.shape[1],
                    )
                )
        report = _report(res)
        if report is not None and category in ("stats", "survey", "explore"):
            if nodes[nid].type == "stats.adjust_p":
                corrections.append(f"{labels.get(nid, nid)}: {report.method}{params_text}")
                continue
            analyses.append(
                t(lang, "analysis", label=labels.get(nid, nid), method=report.method, params=params_text)
            )
            if report.checks:
                from statflow_core.reports.document import TEXT as DOC_TEXT  # status words, translated

                words = DOC_TEXT.get(lang, DOC_TEXT["en"])
                items = ", ".join(f"{c.label} ({words.get(c.status, c.status)})" for c in report.checks)
                checks.append(t(lang, "checks", label=labels.get(nid, nid), items=items))
    if prep:
        out.append((t(lang, "prep_intro", n=len(prep)), prep))
    if analyses:
        out.append((t(lang, "analyses_intro"), analyses))
    for c in checks:
        out.append((c, []))
    if corrections:
        out.append((t(lang, "corrections", items="; ".join(corrections)), []))
    return out


def workflow_diagram(wf: Workflow, order: list[str], labels: dict[str, str]) -> bytes:
    """A PNG of the workflow: one column per depth, numbered boxes (the numbers of the step list) with
    names, and arrows for connections. Drawn with Pillow, which the frozen engine ships (fpdf2 needs it).
    Pillow cannot shape Arabic here, so Arabic names are shown by their step number only."""
    from PIL import Image, ImageDraw, ImageFont

    from statflow_core.reports.render import FONTS, has_arabic

    number = {nid: i for i, nid in enumerate(order, 1)}
    depth: dict[str, int] = {}
    parents: dict[str, list[str]] = {}
    for e in wf.edges:
        parents.setdefault(e.target, []).append(e.source)
    for nid in order:
        depth[nid] = 1 + max((depth.get(p, 0) for p in parents.get(nid, [])), default=-1)
    columns: dict[int, list[str]] = {}
    for nid in order:
        columns.setdefault(depth[nid], []).append(nid)
    box_w, box_h, gap_x, gap_y, pad = 300, 64, 90, 26, 24
    n_cols = max(columns, default=0) + 1
    n_rows = max((len(v) for v in columns.values()), default=1)
    width = pad * 2 + n_cols * box_w + (n_cols - 1) * gap_x
    height = pad * 2 + n_rows * box_h + (n_rows - 1) * gap_y
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    font: Any
    try:
        font = ImageFont.truetype(str(FONTS / "NotoSans-Regular.ttf"), 22)
    except OSError:  # pragma: no cover - fonts ship with the package
        font = ImageFont.load_default()
    pos: dict[str, tuple[int, int]] = {}
    for c, ids in columns.items():
        top = pad + (height - 2 * pad - (len(ids) * box_h + (len(ids) - 1) * gap_y)) // 2
        for r, nid in enumerate(ids):
            pos[nid] = (pad + c * (box_w + gap_x), top + r * (box_h + gap_y))
    for e in wf.edges:
        if e.source in pos and e.target in pos:
            (x0, y0), (x1, y1) = pos[e.source], pos[e.target]
            a, b = (x0 + box_w, y0 + box_h // 2), (x1 - 4, y1 + box_h // 2)
            draw.line([a, b], fill="#555555", width=2)
            draw.polygon([b, (b[0] - 12, b[1] - 6), (b[0] - 12, b[1] + 6)], fill="#555555")
    for nid, (x, y) in pos.items():
        draw.rounded_rectangle(
            [x, y, x + box_w, y + box_h], radius=10, outline="#0072b2", width=3, fill="white"
        )
        name = labels.get(nid, nid)
        text = f"{number[nid]}." if has_arabic(name) else f"{number[nid]}. {name}"
        while draw.textlength(text, font=font) > box_w - 24 and len(text) > 4:
            text = text[:-2].rstrip() + "…"
        w = draw.textlength(text, font=font)
        draw.text((x + (box_w - w) / 2, y + box_h / 2), text, fill="#111111", font=font, anchor="lm")
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def session_text(lang: str) -> str:
    packages = ", ".join(f"{p} {_version(p)}" for p in PACKAGES)
    return t(
        lang,
        "session_items",
        v=__version__,
        py=platform.python_version(),
        packages=packages,
        os=f"{platform.system()} {platform.release()}",
        d=date.today().isoformat(),
    )
