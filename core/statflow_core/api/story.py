"""Story Mode and Dashboard Builder endpoints (ADR 0020)."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from statflow_core.api.export import _write
from statflow_core.graph import Executor, Workflow, WorkflowError
from statflow_core.story import build_story, to_html
from statflow_core.story.dashboard import build_dashboard, chart_warnings, dashboard_html

router = APIRouter(prefix="/api")


class StoryRequest(BaseModel):
    workflow: Workflow
    language: str = "en"
    audience: str = "manager"
    title: str = ""
    context: str = ""
    question: str = ""
    action: str = ""
    main: str | None = None
    format: str = "json"  # json | html
    footer: bool = True
    charts: dict[str, list[str]] = Field(default_factory=dict)  # node id -> PNG (base64) from the UI
    chart_titles: dict[str, str] = Field(default_factory=dict)
    path: str | None = None  # desktop: write the HTML file here


class DashboardRequest(BaseModel):
    workflow: Workflow
    language: str = "en"
    title: str = "Dashboard"
    format: str = "json"  # json | html
    kpis: list[str] | None = None  # chosen KPI ids (html); None = all
    charts: list[str] | None = None  # chosen chart ids (html); None = all
    images: dict[str, str] = Field(default_factory=dict)  # chart id -> PNG (base64)
    footer: bool = True
    path: str | None = None


def _run(request: Request, wf: Workflow, language: str) -> dict[str, Any]:
    executor: Executor = request.app.state.executor
    try:
        return executor.run(wf, language=language) if wf.nodes else {}
    except (WorkflowError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc


def _deliver(name: str, page: str, path: str | None) -> dict[str, Any]:
    if path:
        return {"filename": name, "path": _write(path, page.encode("utf-8"))}
    return {"filename": name, "content": page}


def _filename(title: str) -> str:
    return (re.sub(r"[^\w\-]+", "_", title.strip(), flags=re.UNICODE).strip("_") or "story") + ".html"


@router.post("/story")
def story(req: StoryRequest, request: Request) -> dict[str, Any]:
    s = build_story(
        req.workflow,
        _run(request, req.workflow, req.language),
        audience=req.audience,
        language=req.language,
        title=req.title,
        context=req.context,
        question=req.question,
        action=req.action,
        main=req.main,
    )
    if req.format == "html":
        page = to_html(s, req.charts, footer=req.footer, chart_titles=req.chart_titles)
        return _deliver(_filename(s.title), page, req.path)
    return s.to_dict()


@router.post("/dashboard")
def dashboard(req: DashboardRequest, request: Request) -> dict[str, Any]:
    d = build_dashboard(req.workflow, _run(request, req.workflow, req.language), language=req.language)
    if req.format != "html":
        return d
    kpis = [k for k in d["kpis"] if req.kpis is None or k["id"] in req.kpis]
    charts = [c for c in d["charts"] if req.charts is None or c["id"] in req.charts]
    page = dashboard_html(req.title, kpis, charts, req.images, language=req.language, footer=req.footer)
    return _deliver(_filename(req.title), page, req.path)


class WarningsRequest(BaseModel):
    spec: dict[str, Any]
    language: str = "en"


@router.post("/dashboard/warnings")
def warnings(req: WarningsRequest) -> list[dict[str, str]]:
    return chart_warnings(req.spec, req.language)
