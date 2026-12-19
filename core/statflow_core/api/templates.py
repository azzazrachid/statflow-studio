"""Template gallery: built-in templates plus the user's own ("Save as template")."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from statflow_core.graph import Workflow
from statflow_core.paths import personal_templates_dir, templates_dir
from statflow_core.project.sflow import ProjectFile, ProjectFormatError, load_project, save_project

router = APIRouter(prefix="/api/templates")
PERSONAL = "my_"
ID = re.compile(r"[a-z0-9_]{1,80}")


class SaveTemplate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    workflow: Workflow


def _slug(title: str) -> str:
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_title.lower()).strip("_")[:60]
    return slug or "template"


def _path(template_id: str) -> Path:
    if not ID.fullmatch(template_id):
        raise HTTPException(status_code=404, detail="Unknown template.")
    folder = personal_templates_dir() if template_id.startswith(PERSONAL) else templates_dir()
    path = folder / f"{template_id}.sflow"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Unknown template.")
    return path


def _info(path: Path, personal: bool) -> dict[str, Any] | None:
    try:
        proj = load_project(path)
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (ProjectFormatError, OSError, json.JSONDecodeError):
        return None
    return {
        "id": path.stem,
        "title": proj.title,
        "description": raw.get("description") or proj.ui.get("description", ""),
        "nodes": len(proj.workflow.nodes),
        "personal": personal,
        "category": proj.ui.get("category", "personal" if personal else "general"),
        "available": proj.ui.get("available", True),
    }


@router.get("")
def list_templates() -> list[dict[str, Any]]:
    out = [i for p in sorted(templates_dir().glob("*.sflow")) if (i := _info(p, False))]
    folder = personal_templates_dir()
    if folder.is_dir():
        out += [i for p in sorted(folder.glob(f"{PERSONAL}*.sflow")) if (i := _info(p, True))]
    return out


@router.get("/{template_id}")
def get_template(template_id: str) -> dict[str, Any]:
    return load_project(_path(template_id)).model_dump()


@router.post("")
def save_template(req: SaveTemplate) -> dict[str, Any]:
    folder = personal_templates_dir()
    base = PERSONAL + _slug(req.title)
    template_id, n = base, 2
    while (folder / f"{template_id}.sflow").exists():
        template_id, n = f"{base}_{n}", n + 1
    project = ProjectFile(title=req.title, workflow=req.workflow, ui={"description": req.description})
    save_project(project, folder / f"{template_id}.sflow")
    info = _info(folder / f"{template_id}.sflow", True)
    assert info is not None
    return info


@router.delete("/{template_id}")
def delete_template(template_id: str) -> dict[str, bool]:
    if not template_id.startswith(PERSONAL):
        raise HTTPException(status_code=403, detail="Built-in templates cannot be deleted.")
    _path(template_id).unlink()
    return {"deleted": True}
