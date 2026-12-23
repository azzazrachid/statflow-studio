"""Research projects on disk: one folder per project under the user data directory, saved as JSON."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from statflow_core.paths import user_data_dir
from statflow_core.research.models import (
    ITEM_KINDS,
    KINDS,
    MEASURES,
    VARIABLE_ROLES,
    ResearchProject,
    now,
    slug,
)

ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")


class ResearchError(ValueError):
    """A project that cannot be created or saved: invalid field, duplicate name or unknown id."""


def validate(project: ResearchProject) -> None:
    if not project.title.strip():
        raise ResearchError("A research project needs a title.")
    if project.kind not in KINDS:
        raise ResearchError(f"Unknown project kind '{project.kind}'.")
    names = [v.name.strip().lower() for v in project.variables]
    if any(not n for n in names):
        raise ResearchError("Every variable needs a name.")
    if len(set(names)) != len(names):
        raise ResearchError("Two variables have the same name.")
    for v in project.variables:
        if v.role not in VARIABLE_ROLES:
            raise ResearchError(f"Unknown variable role '{v.role}'.")
        if v.measure not in MEASURES:
            raise ResearchError(f"Unknown measurement level '{v.measure}'.")
    ids = [q.id for q in project.questionnaire]
    if len(set(ids)) != len(ids):
        raise ResearchError("Two questionnaire items have the same id.")
    for q in project.questionnaire:
        if q.kind not in ITEM_KINDS:
            raise ResearchError(f"Unknown question kind '{q.kind}'.")
    if any(not r.authors.strip() for r in project.references):
        raise ResearchError("Every reference needs its authors.")


class ResearchStore:
    def __init__(self, directory: Path | None = None):
        self.directory = directory or user_data_dir() / "research"

    def path(self, project_id: str) -> Path:
        if not ID.fullmatch(project_id):
            raise ResearchError(f"Unknown research project '{project_id}'.")
        return self.directory / project_id / "project.json"

    def create(self, title: str, kind: str = "thesis", language: str = "en") -> ResearchProject:
        if not title.strip():
            raise ResearchError("A research project needs a title.")
        if kind not in KINDS:
            raise ResearchError(f"Unknown project kind '{kind}'.")
        base = slug(title)
        project_id, n = base, 2
        while self.path(project_id).exists():
            project_id, n = f"{base}-{n}", n + 1
        project = ResearchProject(id=project_id, title=title.strip(), kind=kind, language=language)
        return self.save(project)

    def summaries(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        if not self.directory.is_dir():
            return out
        for path in sorted(self.directory.glob("*/project.json")):
            try:
                p = ResearchProject.from_dict(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
            done = p.stages()
            out.append(
                {
                    "id": p.id,
                    "title": p.title,
                    "kind": p.kind,
                    "updated_at": p.updated_at,
                    "done": sum(done.values()),
                    "total": len(done),
                    "next_stage": p.next_stage(),
                }
            )
        return sorted(out, key=lambda x: x["updated_at"], reverse=True)

    def load(self, project_id: str) -> ResearchProject:
        path = self.path(project_id)
        if not path.is_file():
            raise ResearchError(f"Unknown research project '{project_id}'.")
        project = ResearchProject.from_dict(json.loads(path.read_text(encoding="utf-8")))
        project.id = project_id
        return project

    def save(self, project: ResearchProject) -> ResearchProject:
        validate(project)
        project.updated_at = now()
        path = self.path(project.id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(project.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return project

    def update(self, project_id: str, patch: dict[str, Any]) -> ResearchProject:
        current = self.load(project_id)
        merged = {**current.to_dict(), **patch, "id": project_id}
        return self.save(ResearchProject.from_dict(merged))

    def delete(self, project_id: str) -> bool:
        path = self.path(project_id)
        if not path.is_file():
            return False
        path.unlink()
        with_dir = path.parent
        if with_dir.is_dir() and not any(with_dir.iterdir()):
            shutil.rmtree(with_dir, ignore_errors=True)
        return True
