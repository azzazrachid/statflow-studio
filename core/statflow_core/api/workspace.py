"""Code workspace API (ADR 0029): consoles, files, tables from nodes, save as node, OpenCode agent."""

from __future__ import annotations

import queue
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from statflow_core.api.guide import _sse
from statflow_core.graph import Executor, Workflow
from statflow_core.guide import settings as guide_settings
from statflow_core.guide.privacy import SHARING_LEVELS
from statflow_core.nodes.types import NodeError
from statflow_core.workspace import agent as oc
from statflow_core.workspace import rrun
from statflow_core.workspace.session import MANAGER, KernelError, workspace_dir

router = APIRouter(prefix="/api/workspace", tags=["workspace"])
Lang = Literal["python", "r"]
TEXT_FILES = (".py", ".r", ".md", ".txt", ".qmd", ".json", ".yaml", ".yml", ".csv")
MAX_FILE = 2_000_000


class RunRequest(BaseModel):
    ws: str = "default"
    language: Lang = "python"
    code: str = Field(max_length=500_000)


class LoadRequest(BaseModel):
    ws: str = "default"
    language: Lang = "python"
    workflow: Workflow
    node_id: str
    port: str | None = None
    name: str = Field("df", pattern=r"^[A-Za-z_][A-Za-z0-9_.]{0,63}$")


class WsRequest(BaseModel):
    ws: str = "default"
    language: Lang | None = None


class FileWrite(BaseModel):
    ws: str = "default"
    path: str
    content: str = Field(max_length=MAX_FILE)


class CodeRequest(BaseModel):
    code: str = Field(max_length=500_000)


class SaveNodeRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    code: str = Field(max_length=500_000)
    params: list[str] = []
    seed: int = 2027
    summary: str = Field("", max_length=300)


class AgentStart(BaseModel):
    ws: str = "default"
    model: str = ""
    sharing: str = "metadata"


class AgentPrompt(AgentStart):
    prompt: str = Field(min_length=1, max_length=20_000)


class Decision(BaseModel):
    ws: str = "default"
    id: str
    allow: bool


def _inside(folder: Path, rel: str) -> Path:
    path = (folder / rel).resolve()
    if not path.is_relative_to(folder.resolve()) or ".statflow" in path.parts:
        raise HTTPException(status_code=400, detail="Only files inside the workspace folder can be used.")
    return path


@router.get("/status")
def status(ws: str = "default") -> dict[str, Any]:
    cfg = guide_settings.load()
    kernel = MANAGER.kernels.get(ws)
    return {
        "folder": str(workspace_dir(ws)),
        "python_running": bool(kernel and kernel.running),
        "rscript": rrun.find_rscript(),
        "opencode": oc.find_opencode(cfg["opencode_path"]),
        "opencode_model": cfg["opencode_model"],
        "hosted_consent": cfg["opencode_hosted_consent"],
        "agent_running": ws in oc.AGENTS.sessions,
        "terms_checked": oc.TERMS_CHECKED,
    }


@router.post("/run")
def run(req: RunRequest) -> dict[str, Any]:
    folder = workspace_dir(req.ws)
    if req.language == "r":
        return rrun.run(folder, req.code)
    try:
        return MANAGER.kernel(req.ws).request({"op": "run", "code": req.code})
    except KernelError as exc:
        return {
            "ok": False,
            "stdout": "",
            "stderr": "",
            "plots": [],
            "vars": [],
            "error": str(exc),
            "restarted": True,
        }


@router.post("/load")
def load(req: LoadRequest, request: Request) -> dict[str, Any]:
    """Run the workflow up to a node (cached results are reused) and put its table in the console."""
    import pandas as pd

    executor: Executor = request.app.state.executor
    results = executor.run(req.workflow, targets=[req.node_id])
    res = results.get(req.node_id)
    if res is None or res.status not in ("done", "cached"):
        raise HTTPException(status_code=409, detail="That node has no result yet: run it first.")
    tables = {k: v for k, v in res.outputs.items() if isinstance(v, pd.DataFrame)}
    if not tables:
        raise HTTPException(status_code=409, detail="That node has no table output.")
    table = tables.get(req.port or "", next(iter(tables.values())))
    folder = workspace_dir(req.ws)
    if req.language == "python":
        path = folder / ".statflow" / f"{req.name}.parquet"
        table.to_parquet(path)
        out = MANAGER.kernel(req.ws).request({"op": "load", "name": req.name, "path": str(path)})
    else:
        path = folder / ".statflow" / f"{req.name}.csv"
        table.to_csv(path, index=False, encoding="utf-8")
        r_path = str(path).replace("\\", "/").replace('"', '\\"')
        out = rrun.run(folder, f'{req.name} <- read.csv("{r_path}", encoding = "UTF-8", check.names = FALSE)')
    if not out.get("ok"):
        raise HTTPException(status_code=500, detail=out.get("error") or "The table could not be loaded.")
    return {
        "name": req.name,
        "rows": int(table.shape[0]),
        "columns": int(table.shape[1]),
        "vars": out.get("vars", []),
    }


@router.post("/reset")
def reset(req: WsRequest) -> dict[str, Any]:
    if req.language in (None, "python"):
        MANAGER.stop(req.ws)
    if req.language in (None, "r"):
        rrun.reset(workspace_dir(req.ws))
    return {"reset": True}


@router.post("/stop")
def stop(req: WsRequest) -> dict[str, Any]:
    """Stop the console and the agent of this workspace, returning their memory."""
    MANAGER.stop(req.ws)
    oc.AGENTS.stop(req.ws)
    return {"stopped": True}


@router.get("/files")
def files(ws: str = "default") -> dict[str, Any]:
    folder = workspace_dir(ws)
    out = []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if (
            p.is_file()
            and ".statflow" not in rel.parts
            and not rel.name.startswith(".")
            and not rel.name.startswith("opencode.json")
        ):
            out.append(
                {
                    "path": rel.as_posix(),
                    "size": p.stat().st_size,
                    "text": p.suffix.lower() in TEXT_FILES and p.stat().st_size <= MAX_FILE,
                }
            )
    return {"folder": str(folder), "files": out[:500]}


@router.get("/file")
def read_file(path: str, ws: str = "default") -> dict[str, Any]:
    p = _inside(workspace_dir(ws), path)
    if not p.is_file():
        raise HTTPException(status_code=404, detail="No such file.")
    if p.suffix.lower() not in TEXT_FILES or p.stat().st_size > MAX_FILE:
        raise HTTPException(status_code=415, detail="Only text files up to 2 MB open in the editor.")
    return {"path": path, "content": p.read_text(encoding="utf-8", errors="replace")}


@router.put("/file")
def write_file(req: FileWrite) -> dict[str, Any]:
    p = _inside(workspace_dir(req.ws), req.path)
    if p.suffix.lower() not in TEXT_FILES or p.name.startswith("opencode.json"):
        raise HTTPException(status_code=400, detail="Only code and text files can be saved here.")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(req.content, encoding="utf-8")
    return {"path": req.path}


@router.post("/constants")
def constants(req: CodeRequest) -> dict[str, Any]:
    from statflow_core.nodes.custom import constants as find

    return {"constants": find(req.code)}


@router.post("/save-node")
def save_node(req: SaveNodeRequest, request: Request) -> dict[str, Any]:
    from statflow_core.nodes.custom import from_code

    executor: Executor = request.app.state.executor
    try:
        manifest = from_code(
            req.name, req.code, executor.registry, params=req.params, seed=req.seed, summary=req.summary
        )
    except NodeError as exc:
        raise HTTPException(status_code=422, detail=exc.to_dict()) from exc
    return {
        "type": manifest.id,
        "name": manifest.data["name"],
        "params": [p["id"] for p in manifest.parameters],
    }


# -- OpenCode agent -------------------------------------------------------------------------------------


def _agent(req: AgentStart) -> oc.AgentSession:
    if req.sharing not in SHARING_LEVELS:
        raise HTTPException(status_code=422, detail=f"sharing must be one of {', '.join(SHARING_LEVELS)}")
    cfg = guide_settings.load()
    info = oc.find_opencode(cfg["opencode_path"])
    if not info.get("found"):
        raise HTTPException(
            status_code=409, detail={"code": "no_opencode", "message": "OpenCode is not installed."}
        )
    if not info.get("supported"):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "unsupported_version",
                "message": f"OpenCode {info.get('version') or '?'} is not supported: StatFlow needs 2.6 or a "
                "later 2.x version, whose permission rules it can enforce. Update it: opencode upgrade.",
            },
        )
    model = req.model or cfg["opencode_model"]
    if model and oc.model_terms(model) != "local" and not cfg["opencode_hosted_consent"]:
        raise HTTPException(
            status_code=409,
            detail={"code": "consent_needed", "message": "Hosted models need your consent first."},
        )
    try:
        return oc.AGENTS.get(
            req.ws, info["path"], workspace_dir(req.ws), model, allow_data=req.sharing == "full"
        )
    except (oc.AgentError, OSError) as exc:
        raise HTTPException(status_code=502, detail={"code": "agent_failed", "message": str(exc)}) from exc


@router.post("/agent/start")
def agent_start(req: AgentStart) -> dict[str, Any]:
    session = _agent(req)
    return {"models": session.models, "model": session.model}


@router.post("/agent/stream")
def agent_stream(req: AgentPrompt) -> StreamingResponse:
    if not (req.model or guide_settings.load()["opencode_model"]):
        # without a model OpenCode picks its own default, which may be hosted: the user chooses first
        raise HTTPException(status_code=409, detail={"code": "no_model", "message": "Choose a model first."})
    session = _agent(req)
    events: queue.Queue[dict[str, Any]] = queue.Queue()

    def work() -> None:
        try:
            result = session.prompt(req.prompt, events)
            events.put(
                {"type": "done", "stop_reason": result.get("stopReason"), "usage": result.get("usage")}
            )
        except oc.AgentError as exc:
            events.put({"type": "error", "message": str(exc)})
        finally:
            session.events = None
            events.put({"type": "_end"})

    threading.Thread(target=work, daemon=True).start()

    def stream() -> Iterator[bytes]:
        while True:
            event = events.get()
            if event["type"] == "_end":
                return
            if event["type"] != "stopped":
                yield _sse(event)

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.post("/agent/decide")
def agent_decide(req: Decision) -> dict[str, Any]:
    session = oc.AGENTS.sessions.get(req.ws)
    if session is None or not session.decide(req.id, req.allow):
        raise HTTPException(status_code=404, detail="No such request (it may have timed out).")
    return {"decided": True}


@router.post("/agent/cancel")
def agent_cancel(req: WsRequest) -> dict[str, Any]:
    session = oc.AGENTS.sessions.get(req.ws)
    if session is not None:
        session.cancel()
    return {"cancelled": session is not None}
