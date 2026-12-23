"""Reproducibility certificate endpoints (Phase 4): re-run a project, compare with its saved hashes and
render the certificate as PDF, HTML or Word."""

from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from statflow_core.graph import Executor, Workflow, WorkflowError
from statflow_core.reports.certificate import certificate, verify
from statflow_core.reports.render import FORMATS, render

router = APIRouter(prefix="/api/reproducibility")


class CertificateRequest(BaseModel):
    workflow: Workflow
    result_hashes: dict[str, str] = Field(default_factory=dict)
    title: str = "Reproducibility certificate"
    language: str = "en"
    format: str = "pdf"
    verify: bool = True  # re-run now and compare with the saved hashes
    path: str | None = None  # write the file here (desktop); otherwise the bytes are returned


@router.post("/certificate")
def certificate_export(req: CertificateRequest, request: Request) -> dict[str, Any]:
    if req.format not in FORMATS:
        raise HTTPException(status_code=422, detail=f"Unknown format '{req.format}'.")
    verification = None
    if req.verify:
        executor: Executor = request.app.state.executor
        try:
            verification = verify(req.workflow, req.result_hashes, executor)
        except (WorkflowError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
    doc = certificate(
        req.workflow,
        req.result_hashes,
        title=req.title,
        language=req.language,
        verification=verification,
    )
    data = render(doc, req.format, "apa")
    stem = re.sub(r"[^\w\-]+", "_", req.title.strip(), flags=re.UNICODE).strip("_") or "certificate"
    name = f"{stem}.{req.format}"
    if req.path:
        target = Path(req.path).expanduser()
        if not target.parent.is_dir():
            raise HTTPException(status_code=400, detail=f"The folder {target.parent} does not exist.")
        target.write_bytes(data)
        return {
            "path": str(target),
            "filename": name,
            "bytes": len(data),
            "verification": verification,
        }
    return {
        "filename": name,
        "mime": FORMATS[req.format],
        "content_base64": base64.b64encode(data).decode(),
        "verification": verification,
    }
