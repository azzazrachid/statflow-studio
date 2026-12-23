"""Usage log endpoints (Phase 4, §14.2): local settings, events, summary, export and clear.

Nothing here sends anything anywhere; the log lives under the user data directory and only the user
reads or exports it.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from statflow_core.telemetry import Telemetry

router = APIRouter(prefix="/api/telemetry")


class SettingsIn(BaseModel):
    enabled: bool


class EventIn(BaseModel):
    event: str = Field(min_length=1, max_length=41)
    props: dict[str, Any] = Field(default_factory=dict)


@router.get("/settings")
def get_settings() -> dict[str, Any]:
    t = Telemetry()
    return {"enabled": t.enabled(), "events": len(t.events()), "path": str(t.directory)}


@router.put("/settings")
def set_settings(req: SettingsIn) -> dict[str, bool]:
    return {"enabled": Telemetry().set_enabled(req.enabled)}


@router.post("/events")
def record_event(req: EventIn) -> dict[str, bool]:
    try:
        entry = Telemetry().record(req.event, req.props)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"recorded": entry is not None}


@router.get("/summary")
def get_summary() -> dict[str, Any]:
    return Telemetry().summary()


@router.get("/export")
def get_export(format: str = "jsonl") -> dict[str, str]:
    fmt = "csv" if format == "csv" else "jsonl"
    return {"format": fmt, "text": Telemetry().export(fmt)}


@router.delete("")
def clear() -> dict[str, int]:
    return {"cleared": Telemetry().clear()}
