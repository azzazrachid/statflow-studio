"""Discoveries endpoint: exploratory, FDR-corrected patterns in a data node's table (ADR 0018)."""

from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from statflow_core.graph import Executor, Workflow, WorkflowError
from statflow_core.insights import discover

router = APIRouter(prefix="/api/insights")


class DiscoverRequest(BaseModel):
    workflow: Workflow
    node_id: str
    language: str = "en"
    limit: int = 3


@router.post("/discover")
def discoveries(req: DiscoverRequest, request: Request) -> dict[str, Any]:
    executor: Executor = request.app.state.executor
    try:
        res = executor.run(req.workflow, [req.node_id]).get(req.node_id)
    except (WorkflowError, KeyError) as exc:
        raise HTTPException(status_code=422, detail=str(exc).strip("'\"")) from exc
    if res is None or res.status not in ("done", "cached"):
        raise HTTPException(status_code=422, detail="This step has no result yet; fix its error first.")
    df = next((v for v in res.outputs.values() if isinstance(v, pd.DataFrame)), None)
    if df is None:
        raise HTTPException(status_code=422, detail="Discoveries need a step that produces a table.")
    out = discover(df, limit=max(1, min(req.limit, 10)), language=req.language)
    out.pop("all_tests")
    return {**out, "node_id": req.node_id}
