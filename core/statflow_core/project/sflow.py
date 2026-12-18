"""`.sflow` project format, version 1 (see docs/decisions/0003-sflow-format.md).

A UTF-8 JSON document. It stores the workflow and the content hash of every node's last result, so a
re-run can be checked for identity (thesis hypothesis H3).
"""

from __future__ import annotations

import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from statflow_core import __version__
from statflow_core.graph.model import Workflow

FORMAT = "statflow-project"
FORMAT_VERSION = 1


class ProjectFile(BaseModel):
    format: str = FORMAT
    format_version: int = FORMAT_VERSION
    title: str = "Untitled analysis"
    app_version: str = __version__
    created: str = Field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))
    modified: str = Field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))
    environment: dict[str, str] = Field(default_factory=dict)
    workflow: Workflow = Field(default_factory=Workflow)
    result_hashes: dict[str, str] = Field(default_factory=dict)
    ui: dict[str, Any] = Field(default_factory=dict)


class ProjectFormatError(ValueError):
    pass


def environment_info() -> dict[str, str]:
    import numpy
    import pandas

    return {
        "statflow_core": __version__,
        "python": platform.python_version(),
        "pandas": pandas.__version__,
        "numpy": numpy.__version__,
        "os": platform.platform(terse=True),
    }


def save_project(project: ProjectFile, path: Path) -> Path:
    project.modified = datetime.now(UTC).isoformat(timespec="seconds")
    project.app_version = __version__
    project.environment = environment_info()
    path = Path(path)
    if path.suffix.lower() != ".sflow":
        path = path.with_suffix(".sflow")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".sflow.tmp")
    tmp.write_text(project.model_dump_json(indent=2), encoding="utf-8")
    tmp.replace(path)  # atomic on the same volume: never leaves a half-written project
    return path


def load_project(path: Path) -> ProjectFile:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProjectFormatError(f"Cannot read project: {exc}") from exc
    if raw.get("format") != FORMAT:
        raise ProjectFormatError("This file is not a StatFlow project.")
    if int(raw.get("format_version", 0)) > FORMAT_VERSION:
        raise ProjectFormatError(
            "This project was saved by a newer StatFlow version. Please update StatFlow Studio."
        )
    return ProjectFile.model_validate(raw)
