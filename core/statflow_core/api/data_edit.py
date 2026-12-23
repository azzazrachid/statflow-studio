"""Data editing endpoints (Phase 4+): apply the Data tab's spreadsheet edits to the whole table.

The result is written as a new CSV in the user data folder; the interface then adds a read node for it, so
the edited data is a visible step like any other import.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from statflow_core.data.edit import apply_edits
from statflow_core.data.preview import make_preview
from statflow_core.graph import Executor, Workflow, WorkflowError
from statflow_core.nodes.types import NodeError
from statflow_core.paths import user_data_dir

router = APIRouter(prefix="/api/data")


class EditRequest(BaseModel):
    workflow: Workflow
    node_id: str
    edits: list[dict[str, Any]] = Field(default_factory=list)
    title: str = "Edited data"
    expected_hash: str | None = None


@router.post("/edit")
def edit_data(req: EditRequest, request: Request) -> dict[str, Any]:
    executor: Executor = request.app.state.executor
    try:
        results = executor.run(req.workflow, [req.node_id])
    except (WorkflowError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
    res = results.get(req.node_id)
    if res is None or res.status not in ("done", "cached"):
        raise HTTPException(status_code=409, detail="The data step has no result yet: run it first.")
    if req.expected_hash and res.hash != req.expected_hash:
        raise HTTPException(
            status_code=409,
            detail="The data changed since the preview; reopen the Data tab and try again.",
        )
    table = next((v for v in res.outputs.values() if isinstance(v, pd.DataFrame)), None)
    if table is None:
        raise HTTPException(status_code=409, detail="This step does not produce a data table.")
    try:
        edited, changed = apply_edits(table, req.edits)
    except NodeError as exc:
        raise HTTPException(status_code=422, detail=exc.to_dict()["message"]) from exc
    folder = user_data_dir() / "edits"
    folder.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^\w\-]+", "_", req.title.strip(), flags=re.UNICODE).strip("_") or "edited_data"
    path, n = folder / f"{stem}.csv", 1
    while path.exists():
        n += 1
        path = folder / f"{stem}-{n}.csv"
    edited.to_csv(path, index=False, encoding="utf-8")
    return {
        "path": str(path),
        "changed": changed,
        "node": {"type": "io.read_csv", "params": {"path": str(path)}},
        "preview": make_preview(edited),
    }
