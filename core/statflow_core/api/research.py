"""Research project endpoints (StatFlow Research): list, create, read, update and delete one project."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from statflow_core.research import KINDS, STAGES, ResearchError, ResearchProject, ResearchStore

router = APIRouter(prefix="/api/research")


class CreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    kind: str = "thesis"
    language: str = "en"


class UpdateIn(BaseModel):
    patch: dict[str, Any]


def _detail(project: ResearchProject) -> dict[str, Any]:
    return {
        "project": project.to_dict(),
        "stages": project.stages(),
        "next_stage": project.next_stage(),
    }


@router.get("")
def list_projects() -> dict[str, Any]:
    return {"projects": ResearchStore().summaries(), "kinds": list(KINDS), "stages": list(STAGES)}


@router.post("")
def create_project(req: CreateIn) -> dict[str, Any]:
    try:
        return _detail(ResearchStore().create(req.title, req.kind, req.language))
    except ResearchError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    try:
        return _detail(ResearchStore().load(project_id))
    except ResearchError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{project_id}")
def update_project(project_id: str, req: UpdateIn) -> dict[str, Any]:
    try:
        return _detail(ResearchStore().update(project_id, req.patch))
    except ResearchError as exc:
        known = "Unknown research project" in str(exc)
        raise HTTPException(status_code=404 if known else 422, detail=str(exc)) from exc


@router.delete("/{project_id}")
def delete_project(project_id: str) -> dict[str, bool]:
    try:
        return {"deleted": ResearchStore().delete(project_id)}
    except ResearchError:
        return {"deleted": False}
