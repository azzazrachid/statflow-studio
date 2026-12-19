"""Export endpoints: report documents (HTML / Word / PDF) and code (R / Python / Quarto)."""

from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from statflow_core import codegen
from statflow_core.graph import Executor, Workflow, WorkflowError
from statflow_core.reports.document import build_document
from statflow_core.reports.render import FORMATS, render
from statflow_core.reports.themes import THEMES

router = APIRouter(prefix="/api/export")


class ReportRequest(BaseModel):
    workflow: Workflow
    format: str = "docx"
    title: str = "Analysis report"
    author: str = ""
    language: str = "en"
    theme: str = "apa"  # apa · corporate · minimal (looks only; same content)
    level: str = "standard"
    charts: dict[str, list[str]] = Field(
        default_factory=dict
    )  # node id -> PNG images (base64) rendered by the UI
    path: str | None = None  # write the file here (desktop); otherwise the bytes are returned


class CodeRequest(BaseModel):
    workflow: Workflow
    language: str = "python"
    title: str = "StatFlow analysis"
    quarto_engine: str = "python"
    path: str | None = None


def _safe_name(title: str, ext: str) -> str:
    stem = re.sub(r"[^\w\-]+", "_", title.strip(), flags=re.UNICODE).strip("_") or "report"
    return f"{stem}.{ext}"


def _write(path: str, data: bytes) -> str:
    target = Path(path).expanduser()
    if not target.parent.is_dir():
        raise HTTPException(status_code=400, detail=f"The folder {target.parent} does not exist.")
    target.write_bytes(data)
    return str(target)


@router.post("/report")
def export_report(req: ReportRequest, request: Request) -> dict[str, Any]:
    if req.format not in FORMATS:
        raise HTTPException(status_code=422, detail=f"Unknown format '{req.format}'.")
    if req.theme not in THEMES:
        raise HTTPException(status_code=422, detail=f"Unknown theme '{req.theme}'.")
    executor: Executor = request.app.state.executor
    try:
        results = executor.run(req.workflow, language=req.language)
    except (WorkflowError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
    doc = build_document(
        req.workflow,
        results,
        title=req.title,
        author=req.author,
        language=req.language,
        level=req.level,
        charts=req.charts,
    )
    data = render(doc, req.format, req.theme)
    name = _safe_name(req.title, req.format)
    if req.path:
        return {"path": _write(req.path, data), "filename": name, "bytes": len(data)}
    return {"filename": name, "mime": FORMATS[req.format], "content_base64": base64.b64encode(data).decode()}


@router.post("/code")
def export_code(req: CodeRequest) -> dict[str, Any]:
    if req.language not in codegen.LANGUAGES:
        raise HTTPException(status_code=422, detail=f"Unknown language '{req.language}'.")
    try:
        text = codegen.export(req.workflow, req.language, title=req.title, quarto_engine=req.quarto_engine)
    except (WorkflowError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
    name = codegen.file_name(req.title, req.language)
    if req.path:
        return {"path": _write(req.path, text.encode("utf-8")), "filename": name}
    return {"filename": name, "content": text}
