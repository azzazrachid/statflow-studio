# ruff: noqa: E501  (translated report sentences read better on one line)
"""Reproducibility certificate (Phase 4): what a project is, its data fingerprints, its step hashes, and
whether a re-run gives the same results.

Built only from the workflow and its run: the saved node hashes (``result_hashes`` in the project), a fresh
re-run, and SHA-256 of the data files. Nothing here is written by a model.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from statflow_core import __version__
from statflow_core.graph.executor import Executor
from statflow_core.graph.model import Workflow
from statflow_core.nodes.registry import NodeRegistry, get_registry
from statflow_core.reports.document import Block, Document
from statflow_core.reports.reproducibility import data_files

TEXT: dict[str, dict[str, Any]] = {
    "en": {
        "title": "Reproducibility certificate",
        "subtitle": "StatFlow Studio {v} - {d}",
        "identical": "Re-run identical: every step gave the same result as the saved run ({n} steps checked).",
        "changed": "Re-run differs: {k} of {n} saved steps changed. Check the table before relying on this project.",
        "unverified": "Not verified: this certificate records the data fingerprints and the settings of the project. Run it again to compare.",
        "facts": "Project",
        "fact_project": "Title",
        "fact_date": "Date",
        "fact_app": "StatFlow Studio",
        "fact_core": "Engine",
        "fact_python": "Python",
        "fact_os": "System",
        "files": "Data files",
        "file_header": ["File", "SHA-256", "Bytes"],
        "no_files": "No data file: the workflow starts from a node that reads no file.",
        "steps": "Steps",
        "step_header": ["Step", "Node type", "Saved hash", "Re-run hash", "Status"],
        "status_identical": "identical",
        "status_changed": "changed",
        "status_new": "not saved",
        "status_error": "error",
        "fingerprint": "Overall fingerprint: {fp}. It is the SHA-256 of the sorted step hashes and data file hashes, so two certificates with the same fingerprint describe the same analysis on the same data.",
        "none": "-",
    },
    "fr": {
        "title": "Certificat de reproductibilité",
        "subtitle": "StatFlow Studio {v} - {d}",
        "identical": "Réexécution identique : chaque étape a donné le même résultat que l'exécution enregistrée ({n} étapes vérifiées).",
        "changed": "La réexécution diffère : {k} des {n} étapes enregistrées ont changé. Vérifiez le tableau avant de vous fier à ce projet.",
        "unverified": "Non vérifié : ce certificat enregistre les empreintes des données et les réglages du projet. Réexécutez-le pour comparer.",
        "facts": "Projet",
        "fact_project": "Titre",
        "fact_date": "Date",
        "fact_app": "StatFlow Studio",
        "fact_core": "Moteur",
        "fact_python": "Python",
        "fact_os": "Système",
        "files": "Fichiers de données",
        "file_header": ["Fichier", "SHA-256", "Octets"],
        "no_files": "Aucun fichier de données : le workflow part d'un nœud qui ne lit aucun fichier.",
        "steps": "Étapes",
        "step_header": ["Étape", "Type de nœud", "Empreinte enregistrée", "Empreinte réexécutée", "Statut"],
        "status_identical": "identique",
        "status_changed": "modifiée",
        "status_new": "non enregistrée",
        "status_error": "erreur",
        "fingerprint": "Empreinte globale : {fp}. C'est le SHA-256 des empreintes triées des étapes et des fichiers de données : deux certificats avec la même empreinte décrivent la même analyse sur les mêmes données.",
        "none": "-",
    },
    "ar": {
        "title": "شهادة قابلية إعادة الإنتاج",
        "subtitle": "StatFlow Studio {v} - {d}",
        "identical": "إعادة التشغيل مطابقة: أعطت كل خطوة النتيجة نفسها المحفوظة ({n} خطوة تم التحقق منها).",
        "changed": "إعادة التشغيل مختلفة: تغيّرت {k} من {n} خطوة محفوظة. راجع الجدول قبل الاعتماد على هذا المشروع.",
        "unverified": "غير مُتحقَّق منها: تسجّل هذه الشهادة بصمات البيانات وإعدادات المشروع. أعد تشغيله للمقارنة.",
        "facts": "المشروع",
        "fact_project": "العنوان",
        "fact_date": "التاريخ",
        "fact_app": "StatFlow Studio",
        "fact_core": "المحرك",
        "fact_python": "Python",
        "fact_os": "النظام",
        "files": "ملفات البيانات",
        "file_header": ["الملف", "SHA-256", "البايتات"],
        "no_files": "لا يوجد ملف بيانات: يبدأ سير العمل من عقدة لا تقرأ أي ملف.",
        "steps": "الخطوات",
        "step_header": ["الخطوة", "نوع العقدة", "البصمة المحفوظة", "بصمة إعادة التشغيل", "الحالة"],
        "status_identical": "مطابقة",
        "status_changed": "متغيرة",
        "status_new": "غير محفوظة",
        "status_error": "خطأ",
        "fingerprint": "البصمة الإجمالية: {fp}. وهي SHA-256 لبصمات الخطوات وملفات البيانات مرتبةً، فشهادتان بالبصمة نفسها تصفان التحليل نفسه على البيانات نفسها.",
        "none": "-",
    },
}


def t(lang: str, key: str, **kw: Any) -> str:
    text = TEXT.get(lang, TEXT["en"]).get(key) or TEXT["en"][key]
    return str(text).format(**kw)


def row(lang: str, key: str) -> list[str]:
    value = TEXT.get(lang, TEXT["en"]).get(key) or TEXT["en"][key]
    return [str(v) for v in value]


def fingerprint(node_hashes: dict[str, str], files: list[dict[str, Any]]) -> str:
    """SHA-256 of the sorted step hashes and data file hashes: equal analysis, equal fingerprint."""
    canonical = json.dumps(
        {
            "nodes": dict(sorted(node_hashes.items())),
            "files": sorted((str(f["file"]), str(f["sha256"])) for f in files),
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify(
    workflow: Workflow | dict[str, Any],
    saved: dict[str, str],
    executor: Executor,
    project_dir: Path | None = None,
) -> dict[str, Any]:
    """Re-run the workflow and compare each step's hash with the saved one."""
    wf = workflow if isinstance(workflow, Workflow) else Workflow.model_validate(workflow)
    results = executor.run(wf, project_dir=project_dir)
    rows = []
    for n in wf.nodes:
        res = results.get(n.id)
        current = (res.hash or "") if res is not None else ""
        before = saved.get(n.id, "")
        if res is not None and res.status == "error":
            status = "error"
        elif not before:
            status = "new"
        elif current == before:
            status = "identical"
        else:
            status = "changed"
        rows.append({"node": n.id, "type": n.type, "saved": before, "current": current, "status": status})
    checked = [r for r in rows if r["saved"]]
    changed = sum(1 for r in checked if r["status"] != "identical")
    identical = bool(checked) and changed == 0 and not any(r["status"] == "error" for r in rows)
    return {"nodes": rows, "identical": identical, "checked": len(checked), "changed": changed}


def certificate(
    workflow: Workflow | dict[str, Any],
    saved: dict[str, str] | None = None,
    *,
    title: str = "",
    language: str = "en",
    verification: dict[str, Any] | None = None,
    project_dir: Path | None = None,
    registry: NodeRegistry | None = None,
) -> Document:
    """The certificate as a report Document (rendered to PDF/HTML/Word by ``reports.render``)."""
    wf = workflow if isinstance(workflow, Workflow) else Workflow.model_validate(workflow)
    registry = registry or get_registry()
    lang = language if language in TEXT else "en"
    saved = saved or {}
    files = data_files(wf, registry, project_dir)
    hashes = {r["node"]: r["current"] for r in (verification or {}).get("nodes", []) if r["current"]}
    fp = fingerprint(hashes or saved, files)
    doc = Document(
        title,
        t(lang, "subtitle", v=__version__, d=datetime.now(UTC).date().isoformat()),
        "",
        lang,
    )
    if verification is None or not verification["checked"]:
        doc.blocks.append(Block("paragraph", t(lang, "unverified"), style="muted"))
    elif verification["identical"]:
        doc.blocks.append(Block("paragraph", t(lang, "identical", n=verification["checked"]), style="answer"))
    else:
        doc.blocks.append(
            Block(
                "paragraph",
                t(lang, "changed", k=verification["changed"], n=verification["checked"]),
                style="answer",
            )
        )
    doc.blocks.append(Block("heading", t(lang, "facts"), level=2))
    doc.blocks.append(
        Block(
            "table",
            headers=["", ""],
            rows=[
                [t(lang, "fact_project"), title or "-"],
                [t(lang, "fact_date"), datetime.now(UTC).isoformat(timespec="seconds")],
                [t(lang, "fact_app"), __version__],
                [t(lang, "fact_core"), f"{__version__} (Python {sys.version.split()[0]})"],
                [t(lang, "fact_python"), platform.python_version()],
                [t(lang, "fact_os"), f"{platform.system()} {platform.release()}"],
            ],
        )
    )
    doc.blocks.append(Block("heading", t(lang, "files"), level=2))
    if files:
        doc.blocks.append(
            Block(
                "table",
                headers=row(lang, "file_header"),
                rows=[[f["file"], f["sha256"], str(f["size"])] for f in files],
            )
        )
    else:
        doc.blocks.append(Block("paragraph", t(lang, "no_files"), style="muted"))
    doc.blocks.append(Block("heading", t(lang, "steps"), level=2))
    rows = (verification or {}).get("nodes") or [
        {"node": k, "type": "", "saved": v, "current": "", "status": ""} for k, v in sorted(saved.items())
    ]
    doc.blocks.append(
        Block(
            "table",
            headers=row(lang, "step_header"),
            rows=[
                [
                    r["node"],
                    r["type"],
                    r["saved"][:12] or t(lang, "none"),
                    r["current"][:12] or t(lang, "none"),
                    t(lang, f"status_{r['status']}") if r["status"] else "",
                ]
                for r in rows
            ],
        )
    )
    doc.blocks.append(Block("paragraph", t(lang, "fingerprint", fp=fp), style="technical"))
    return doc
