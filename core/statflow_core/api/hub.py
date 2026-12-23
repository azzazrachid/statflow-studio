"""StatFlow Hub endpoints (workflow marketplace): browse, details, install, uninstall, open.

The index is local (bundled official workflows + what the user installed); nothing is downloaded.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from statflow_core.hub import HubError, HubLibrary

router = APIRouter(prefix="/api/hub")


@router.get("")
def list_workflows(q: str = "", category: str = "", method: str = "") -> dict[str, Any]:
    library = HubLibrary()
    return {
        "workflows": [w.to_dict() for w in library.search(q, category, method)],
        "categories": library.categories(),
        "methods": library.methods(),
    }


@router.get("/installed")
def installed() -> list[dict[str, Any]]:
    return [w.to_dict() for w in HubLibrary().installed()]


@router.get("/{workflow_id}")
def detail(workflow_id: str) -> dict[str, Any]:
    library = HubLibrary()
    try:
        workflow = library.get(workflow_id)
        return {
            "workflow": workflow.to_dict(),
            "project": library.project(workflow_id).model_dump(),
            "missing_nodes": library.missing_nodes(workflow_id),
        }
    except HubError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{workflow_id}/install")
def install(workflow_id: str) -> dict[str, Any]:
    try:
        workflow = HubLibrary().install(workflow_id)
    except HubError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"installed": True, "workflow": workflow.to_dict()}


@router.delete("/{workflow_id}")
def uninstall(workflow_id: str) -> dict[str, bool]:
    return {"uninstalled": HubLibrary().uninstall(workflow_id)}
