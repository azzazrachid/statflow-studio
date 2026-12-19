"""REST API used by the desktop and web UI."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from statflow_core import __version__
from statflow_core.graph import Executor, OutputCache, Workflow, WorkflowError
from statflow_core.nodes.registry import NodeRegistry, get_registry
from statflow_core.paths import sample_data_dir, user_data_dir
from statflow_core.project.sflow import ProjectFile, ProjectFormatError, load_project, save_project

TOKEN_HEADER = "X-StatFlow-Token"
ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "tauri://localhost",
    "http://tauri.localhost",
    "https://tauri.localhost",
]
MAX_UPLOAD_BYTES = 512 * 1024 * 1024


class RunRequest(BaseModel):
    workflow: Workflow
    targets: list[str] | None = None
    language: str = "en"  # language of result sentences
    manual: bool = False  # run policy "manual": heavy nodes wait for an explicit run (brief §5.3)
    force: list[str] | None = None  # nodes the user ran explicitly (▶)


class NodeRequest(BaseModel):
    workflow: Workflow
    node_id: str
    params: dict[str, Any] | None = None  # proposed parameters (default: the node's current ones)


class SaveRequest(BaseModel):
    path: str
    project: ProjectFile


class LoadRequest(BaseModel):
    path: str


def create_app(registry: NodeRegistry | None = None, token: str | None = None) -> FastAPI:
    registry = registry or get_registry()
    token = token if token is not None else os.environ.get("STATFLOW_TOKEN", "")
    executor = Executor(registry, OutputCache())
    app = FastAPI(
        title="StatFlow Core", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json"
    )
    app.state.executor = executor

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def check_token(request: Request, call_next: Any) -> Any:
        # the sidecar only listens on 127.0.0.1; the per-launch token stops other local web pages
        # from driving it (they cannot read the token from the desktop shell)
        if (
            token
            and request.method != "OPTIONS"
            and request.url.path.startswith("/api/")
            and request.url.path != "/api/docs"
        ):
            supplied = request.headers.get(TOKEN_HEADER, "")
            if not secrets.compare_digest(supplied, token):
                return JSONResponse({"detail": "Missing or invalid token"}, status_code=401)
        return await call_next(request)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "nodes": len(registry.all()),
            "manifest_errors": registry.errors,
        }

    @app.get("/api/nodes")
    def nodes(language: str = "en") -> list[dict[str, Any]]:
        from statflow_core.nodes.i18n import localized_manifest
        from statflow_core.nodes.validation import effective_impact, effective_level

        out = []
        for m in registry.all():
            data = localized_manifest(m, language)
            for spec in data.get("parameters", []):
                spec["level"] = effective_level(spec)  # v1 levels mapped (ADR 0023)
                spec["impact"] = effective_impact(spec, data["category"])
            out.append(data)
        return out

    @app.post("/api/workflow/columns")
    def workflow_columns(req: NodeRequest) -> dict[str, Any]:
        """Columns arriving at each input of a node, before the analysis runs (ADR 0025)."""
        from statflow_core.graph.propagation import input_columns

        try:
            return {"ports": input_columns(executor, req.workflow, req.node_id)}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown node {exc}") from exc

    @app.post("/api/nodes/validate")
    def validate_node(req: NodeRequest) -> dict[str, Any]:
        """All problems with a node's parameters (the same engine as runs, AI and parser use)."""
        from statflow_core.graph.propagation import input_columns
        from statflow_core.nodes.validation import columns_from_preview, validate_params
        from statflow_core.project.migrations import migrate_workflow

        wf, _ = migrate_workflow(req.workflow, registry)
        try:
            node = wf.node(req.node_id)
            manifest = registry.get(node.type)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown node {exc}") from exc
        ports = input_columns(executor, wf, req.node_id)
        columns = {port: columns_from_preview(cols) for port, cols in ports.items() if cols is not None}
        params = req.params if req.params is not None else node.params
        issues = validate_params(manifest, params, columns)
        return {"issues": [i.to_dict() for i in issues], "ports": ports}

    @app.post("/api/workflow/validate")
    def validate(req: RunRequest) -> dict[str, Any]:
        try:
            order = executor.validate(req.workflow)
        except (WorkflowError, KeyError) as exc:
            return {"valid": False, "error": str(exc).strip("'\"")}
        return {"valid": True, "order": order}

    @app.post("/api/workflow/run")
    def run(req: RunRequest) -> dict[str, Any]:
        try:
            results = executor.run(
                req.workflow, req.targets, language=req.language, manual=req.manual, force=req.force
            )
        except (WorkflowError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
        from statflow_core.project.migrations import migrate_workflow

        _, migrated = migrate_workflow(req.workflow, registry)
        return {
            "results": {k: r.to_dict() for k, r in results.items()},
            "migrated": migrated,  # nodes whose parameters were brought up to date (ADR 0023)
            "cache": {
                "hits": executor.cache.hits,
                "misses": executor.cache.misses,
                "entries": len(executor.cache),
            },
        }

    @app.post("/api/cache/clear")
    def clear_cache() -> dict[str, str]:
        executor.cache.clear()
        return {"status": "cleared"}

    @app.get("/api/sample-data")
    def sample_data() -> list[dict[str, Any]]:
        root = sample_data_dir()
        if not root.is_dir():
            return []
        return [
            {"name": p.name, "uri": f"sample://{p.name}", "size": p.stat().st_size}
            for p in sorted(root.glob("*.csv"))
        ]

    @app.post("/api/files/upload")
    async def upload(file: UploadFile = File(...)) -> dict[str, Any]:  # noqa: B008
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File is larger than 512 MB.")
        digest = hashlib.sha256(data).hexdigest()[:12]
        safe = re.sub(r"[^\w.\- ]", "_", Path(file.filename or "data.csv").name, flags=re.UNICODE)
        dest = user_data_dir() / "uploads" / f"{digest}_{safe}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            dest.write_bytes(data)
        return {"path": str(dest), "name": safe, "size": len(data)}

    @app.post("/api/project/save")
    def project_save(req: SaveRequest) -> dict[str, str]:
        try:
            path = save_project(req.project, Path(req.path))
        except OSError as exc:
            raise HTTPException(status_code=400, detail=f"Cannot save: {exc.strerror or exc}") from exc
        return {"path": str(path)}

    from statflow_core.api.academy import router as academy_router
    from statflow_core.api.export import router as export_router
    from statflow_core.api.guidance import router as guidance_router
    from statflow_core.api.guide import router as guide_router
    from statflow_core.api.insights import router as insights_router
    from statflow_core.api.story import router as story_router
    from statflow_core.api.templates import router as templates_router

    app.include_router(guidance_router)
    app.include_router(export_router)
    app.include_router(guide_router)
    app.include_router(insights_router)
    app.include_router(templates_router)
    app.include_router(academy_router)
    app.include_router(story_router)

    @app.post("/api/project/load")
    def project_load(req: LoadRequest) -> dict[str, Any]:
        try:
            return load_project(Path(req.path)).model_dump()
        except ProjectFormatError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app
