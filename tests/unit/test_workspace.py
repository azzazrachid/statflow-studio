"""Code workspace (ADR 0029): console, R runner, save as node, API, OpenCode adapter (fake ACP server)."""

from __future__ import annotations

import json
import queue
import sys
import threading
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.nodes.custom import constants, from_code
from statflow_core.workspace import agent as oc
from statflow_core.workspace import kernel, rrun
from statflow_core.workspace.session import MANAGER

from ..conftest import wf

FAKE_ACP = Path(__file__).parent / "fixtures" / "fake_acp.py"
READ = {"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}


@pytest.fixture
def ws():
    ws_id = f"t{uuid.uuid4().hex[:8]}"
    yield ws_id
    MANAGER.stop(ws_id)
    oc.AGENTS.stop(ws_id)


# -- console (in process) ----------------------------------------------------------------------------------


def test_kernel_run_output_error_line_and_variables():
    ns = kernel.fresh_namespace()
    out = kernel.run("x = [1, 2, 3]\ntotal = sum(x)\nprint('total', total)", ns)
    assert out["ok"] and out["stdout"] == "total 6\n"
    assert {v["name"]: v["shape"] for v in out["vars"]} == {"total": "", "x": "3"}
    bad = kernel.run("y = 1\nz = y / 0", ns)
    assert not bad["ok"] and bad["error"] == "ZeroDivisionError: division by zero (line 2)"
    assert kernel.run("if True print(1)", ns)["error"].startswith("SyntaxError")


def test_describe_dataframe_and_hidden_names():
    import pandas as pd

    ns = {"df": pd.DataFrame({"a": [1, 2], "é": [3, 4]}), "_tmp": 1, "pd": pd, "f": print}
    (v,) = kernel.variables(ns)
    assert v == {"name": "df", "type": "DataFrame", "shape": "2 × 2", "preview": "a, é"}


def test_console_process_keeps_variables_and_restarts_after_timeout(ws):
    k = MANAGER.kernel(ws)
    first = k.request({"op": "run", "code": "a = 21"})
    assert first["ok"] and first["restarted"]  # started on first use
    second = k.request({"op": "run", "code": "print(a * 2)"})
    assert second["stdout"] == "42\n" and not second["restarted"]
    with pytest.raises(Exception, match="longer than 1 s"):
        k.request({"op": "run", "code": "import time\ntime.sleep(10)"}, timeout=1)
    assert k.request({"op": "vars"})["vars"] == []  # a fresh console


# -- R (only where R is installed) ------------------------------------------------------------------------

needs_r = pytest.mark.skipif(rrun.find_rscript() is None, reason="R is not installed")


@needs_r
def test_r_session_persists_between_runs(odd_dir: Path):
    out = rrun.run(odd_dir, "x <- c(2, 4, 9)\nprint(mean(x))\nplot(x)")
    assert out["ok"] and out["stdout"] == "[1] 5" and len(out["plots"]) == 1
    assert out["vars"] == [{"name": "x", "type": "numeric", "shape": "3", "preview": ""}]
    again = rrun.run(odd_dir, "print(sum(x))\nstop('boom')")
    assert again["stdout"] == "[1] 15" and again["error"] == "Error: boom" and not again["ok"]


def test_r_missing_is_reported(tmp_path: Path):
    out = rrun.run(tmp_path, "1", rscript=None) if rrun.find_rscript() is None else {"code": "no_r"}
    assert out["code"] == "no_r"


# -- save as node ----------------------------------------------------------------------------------------

CODE = (
    "threshold = 60\nlabel = 'high'\n"
    + "result = df[df['math_score'] > threshold].copy()\nresult['flag'] = label\n"
)


def test_constants_found():
    assert [(c["name"], c["type"]) for c in constants(CODE)] == [
        ("threshold", "integer"),
        ("label", "string"),
    ]
    assert constants("x = (") == []


def test_code_node_parameters_and_seed_repeat(registry, executor):
    from statflow_core.graph import Workflow

    m = from_code(
        "High scorers",
        CODE + "result['noise'] = np.random.normal(size=len(result))\n",
        registry,
        params=["threshold", "label"],
        seed=7,
    )
    assert m.id.startswith("custom.high_scorers") and [p["id"] for p in m.parameters] == [
        "threshold",
        "label",
        "seed",
    ]

    def run(t: int):
        flow = wf(
            [READ, {"id": "c", "type": m.id, "params": {"threshold": t, "label": "x", "seed": 7}}],
            [("read", "table", "c", "table")],
        )
        return executor.run(Workflow.model_validate(flow))["c"].outputs["table"]

    a, b = run(60), run(70)
    assert len(b) < len(a) and set(a["flag"]) == {"x"}  # the node's values replace the code's constants
    executor.cache.clear() if hasattr(executor.cache, "clear") else None
    assert run(60)["noise"].iloc[0] == a["noise"].iloc[0]  # same seed, same numbers


def test_code_node_rejects_bad_code(registry):
    from statflow_core.nodes.types import NodeError

    with pytest.raises(NodeError, match="syntax"):
        from_code("bad", "x = (", registry)


# -- API ------------------------------------------------------------------------------------------------


def test_api_run_files_and_paths(ws):
    c = TestClient(create_app())
    out = c.post("/api/workspace/run", json={"ws": ws, "code": "n = 3\nprint(n + 1)"}).json()
    assert out["ok"] and out["stdout"] == "4\n"
    assert c.put(
        "/api/workspace/file", json={"ws": ws, "path": "analyse é.py", "content": "print(1)\n"}
    ).is_success
    listed = c.get("/api/workspace/files", params={"ws": ws}).json()["files"]
    assert [f["path"] for f in listed] == ["analyse é.py"]
    assert (
        c.get("/api/workspace/file", params={"ws": ws, "path": "analyse é.py"}).json()["content"]
        == "print(1)\n"
    )
    assert c.get("/api/workspace/file", params={"ws": ws, "path": "../../x.py"}).status_code == 400
    assert (
        c.put("/api/workspace/file", json={"ws": ws, "path": "opencode.jsonc", "content": "{}"}).status_code
        == 400
    )
    assert c.put("/api/workspace/file", json={"ws": ws, "path": "run.exe", "content": ""}).status_code == 400


def test_api_load_node_table_into_python(ws):
    c = TestClient(create_app())
    body = {"ws": ws, "workflow": wf([READ]), "node_id": "read", "name": "students"}
    out = c.post("/api/workspace/load", json=body).json()
    assert out["rows"] == 300 and out["columns"] > 5
    assert any(v["name"] == "students" and v["type"] == "DataFrame" for v in out["vars"])
    run = c.post("/api/workspace/run", json={"ws": ws, "code": "print(len(students))"}).json()
    assert run["stdout"] == "300\n"
    again = c.post("/api/workspace/load", json={**body, "name": "s2"})  # the cached result is used
    assert again.status_code == 200 and again.json()["rows"] == 300


def test_api_save_node_registers_it():
    c = TestClient(create_app())
    out = c.post(
        "/api/workspace/save-node", json={"name": "Flag", "code": CODE, "params": ["threshold"]}
    ).json()
    assert out["params"] == ["threshold", "seed"]
    assert out["type"] in {n["id"] for n in c.get("/api/nodes").json()}
    bad = c.post("/api/workspace/save-node", json={"name": "Bad", "code": "x = ("})
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "syntax_error"


def test_api_agent_needs_opencode_and_consent(ws, monkeypatch):
    c = TestClient(create_app())
    monkeypatch.setattr(oc, "find_opencode", lambda path="": {"found": False})
    r = c.post("/api/workspace/agent/start", json={"ws": ws})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "no_opencode"
    old = {"found": True, "path": "opencode", "version": "1.19.3", "supported": False}
    monkeypatch.setattr(oc, "find_opencode", lambda path="": old)
    r = c.post("/api/workspace/agent/start", json={"ws": ws, "model": "ollama/qwen2.5:7b"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "unsupported_version"
    ok = {"found": True, "path": "opencode", "version": "2.6.6", "supported": True}
    monkeypatch.setattr(oc, "find_opencode", lambda path="": ok)
    r = c.post("/api/workspace/agent/start", json={"ws": ws, "model": "opencode/deepseek-v4.1-flash-free"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "consent_needed"
    assert c.get("/api/workspace/status", params={"ws": ws}).json()["hosted_consent"] is False
    r = c.post("/api/workspace/agent/stream", json={"ws": ws, "prompt": "hi"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "no_model"


# -- OpenCode adapter ------------------------------------------------------------------------------------


def test_version_support():
    assert oc.parse_version("\x1b[2mv\x1b[0m\x1b[1m2.6.6\x1b[0m\n") == "2.6.6"
    assert oc.parse_version("opencode 1.19.3") == "1.19.3" and oc.parse_version("") == ""
    assert oc._version("2.6.6") == (2, 6, 6) and oc._version("v2.10.0-beta") == (2, 10, 0)
    assert oc._version("1.19.3")[:2] < oc.MIN_VERSION


def test_model_terms():
    assert oc.model_terms("ollama/qwen2.5:7b") == "local"
    assert oc.model_terms("opencode/deepseek-v4.1-flash-free") == "zero_retention"
    assert oc.model_terms("opencode/iceman-free") == "check_terms"  # used for training per its terms
    assert oc.model_terms("anthropic/claude-x") == "check_terms"


def test_workspace_config_asks_and_denies():
    cfg = oc.workspace_config("ollama/qwen2.5:7b", allow_data=False)
    rules = {(r["action"], r["resource"]): r["effect"] for r in cfg["permissions"]}
    assert all(rules[(a, "*")] == "ask" for a in ("edit", "write", "shell"))
    assert rules[("edit", "opencode.json*")] == "deny" and rules[("read", "*.csv")] == "deny"
    assert cfg["share"] == "disabled" and cfg["model"] == "ollama/qwen2.5:7b"
    assert not any(r["action"] == "read" for r in oc.workspace_config("", allow_data=True)["permissions"])


def test_isolated_env_never_uses_user_config(tmp_path: Path):
    env = oc.isolated_env(tmp_path / "oc é")
    assert all(
        env[v].startswith(str(tmp_path)) for v in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME")
    )
    cfg = json.loads(
        (tmp_path / "oc é" / "config" / "opencode" / "opencode.json").read_text(encoding="utf-8")
    )
    assert cfg == {"update": "disable", "share": "disabled"}


def _session(folder: Path) -> oc.AgentSession:
    return oc.AgentSession(
        "fake",
        folder,
        "ollama/qwen2.5:7b",
        False,
        oc.isolated_env(folder / ".oc"),
        command=[sys.executable, str(FAKE_ACP)],
    )


@pytest.mark.parametrize("allow", [True, False])
def test_acp_permission_is_asked_and_never_allow_always(odd_dir: Path, allow: bool):
    s = _session(odd_dir)
    try:
        assert [m["terms"] for m in s.models] == ["local", "zero_retention", "check_terms"]
        events: queue.Queue = queue.Queue()
        seen: list[dict] = []

        def answer() -> None:
            while True:
                e = events.get()
                seen.append(e)
                if e["type"] == "permission":
                    assert e["kind"] == "edit" and e["detail"]["content"] == "x = 1\n"
                    assert e["detail"]["path"] == e["title"] == "notes.py"  # relative to the workspace
                    s.decide(e["id"], allow)
                if e["type"] == "permission_done":
                    return

        t = threading.Thread(target=answer, daemon=True)
        t.start()
        assert s.prompt("make notes", events, timeout=30)["stopReason"] == "end_turn"
        t.join(10)
        assert (odd_dir / "chosen.txt").read_text(encoding="utf-8") == ("once\n" if allow else "no\n")
        assert (odd_dir / "notes.py").exists() is allow
        assert any(e["type"] == "text" and e["text"] == "Writing notes.py" for e in seen)
        assert json.loads((odd_dir / "opencode.jsonc").read_text(encoding="utf-8"))["share"] == "disabled"
    finally:
        s.stop()


def test_acp_cancel_rejects_open_requests(odd_dir: Path):
    s = _session(odd_dir)
    try:
        events: queue.Queue = queue.Queue()
        done: dict = {}
        th = threading.Thread(target=lambda: done.update(s.prompt("x", events, timeout=30)), daemon=True)
        th.start()
        while events.get(timeout=10)["type"] != "permission":
            pass
        s.cancel()
        th.join(10)
        assert done["stopReason"] == "end_turn"
        assert (odd_dir / "chosen.txt").read_text(encoding="utf-8") == "no\n" and not (
            odd_dir / "notes.py"
        ).exists()
    finally:
        s.stop()
