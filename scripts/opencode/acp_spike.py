"""OpenCode study (ADR 0029): drive `opencode acp` over stdio JSON-RPC with an isolated config.

    python scripts/opencode/acp_spike.py <folder> [model] [prompt]

<folder> must contain opencode_bin/opencode.exe (official release, SHA-256 checked against SHA256SUMS);
the script creates "<folder>/oc ws é" (workspace) and "<folder>/oc_iso" (OpenCode's config, data, cache and
state, so the user's own ~/.config/opencode is never read). Every permission request is rejected.
Development only: nothing here ships with StatFlow.
"""

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

S = Path(sys.argv[1])
MODEL = sys.argv[2] if len(sys.argv) > 2 else "ollama/qwen2.5:3b"
PROMPT = (
    sys.argv[3]
    if len(sys.argv) > 3
    else "Use your write tool to create a file named note.txt containing the word hello. Do nothing else."
)
exe = S / "opencode_bin" / "opencode.exe"
iso = S / "oc_iso"
ws = S / "oc ws é"
ws.mkdir(exist_ok=True)
(ws / "opencode.jsonc").write_text(
    json.dumps(
        {
            "$schema": "https://opencode.ai/config.json",
            "model": MODEL,
            "share": "disabled",
            "permissions": [
                {"action": "shell", "resource": "*", "effect": "ask"},
                {"action": "edit", "resource": "*", "effect": "ask"},
                {"action": "write", "resource": "*", "effect": "ask"},
                {"action": "read", "resource": "*.csv", "effect": "deny"},
            ],
        },
        indent=2,
    ),
    encoding="utf-8",
)
env = os.environ | {
    k: str(iso / v)
    for k, v in {
        "XDG_CONFIG_HOME": "config",
        "XDG_DATA_HOME": "data",
        "XDG_CACHE_HOME": "cache",
        "XDG_STATE_HOME": "state",
    }.items()
}
t0 = time.time()
p = subprocess.Popen(
    [str(exe), "acp"],
    cwd=ws,
    env=env,
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    bufsize=1,
)
err_lines = []
threading.Thread(target=lambda: [err_lines.append(line) for line in p.stderr], daemon=True).start()
nid = 0


def send(method, params, id_=True):
    global nid
    msg = {"jsonrpc": "2.0", "method": method, "params": params}
    if id_:
        nid += 1
        msg["id"] = nid
    p.stdin.write(json.dumps(msg) + "\n")
    p.stdin.flush()
    return nid


def reply(id_, result):
    p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": id_, "result": result}) + "\n")
    p.stdin.flush()


def wait(id_, timeout=600, log=None):
    end = time.time() + timeout
    while time.time() < end:
        line = p.stdout.readline()
        if not line:
            return None
        m = json.loads(line)
        if m.get("id") == id_ and "method" not in m:
            return m
        if log is not None:
            log(m)
    return None


events = {"updates": 0, "kinds": {}, "permissions": [], "fs_writes": [], "text": ""}


def log(m):
    meth = m.get("method")
    if meth == "session/update":
        u = m["params"].get("update", {})
        k = u.get("sessionUpdate")
        events["updates"] += 1
        events["kinds"][k] = events["kinds"].get(k, 0) + 1
        if k == "agent_message_chunk":
            events["text"] += (u.get("content") or {}).get("text", "")
    elif meth == "session/request_permission":
        opts = m["params"].get("options", [])
        tc = m["params"].get("toolCall", {})
        events["permissions"].append(
            {"title": tc.get("title"), "kind": tc.get("kind"), "options": [o.get("kind") for o in opts]}
        )
        rej = next((o for o in opts if o.get("kind", "").startswith("reject")), opts[-1])
        reply(m["id"], {"outcome": {"outcome": "selected", "optionId": rej["optionId"]}})
    elif meth == "fs/write_text_file":
        events["fs_writes"].append(m["params"].get("path"))
        Path(m["params"]["path"]).write_text(m["params"]["content"], encoding="utf-8")
        reply(m["id"], None)
    elif meth == "fs/read_text_file":
        reply(m["id"], {"content": Path(m["params"]["path"]).read_text(encoding="utf-8")})
    elif "id" in m and meth:
        events.setdefault("other_requests", []).append(meth)


r = wait(
    send(
        "initialize",
        {
            "protocolVersion": 1,
            "clientCapabilities": {"fs": {"readTextFile": True, "writeTextFile": True}, "terminal": False},
        },
    ),
    120,
)
print("initialize:", json.dumps(r.get("result") if r else r)[:400], f"({time.time() - t0:.1f}s)")
r = wait(send("session/new", {"cwd": str(ws), "mcpServers": []}), 120)
print("session/new:", json.dumps(r)[:300])
sid = r["result"]["sessionId"]
(ws / "students.csv").write_text("id,score\n1,10\n", encoding="utf-8")
prompt = PROMPT
t1 = time.time()
r = wait(send("session/prompt", {"sessionId": sid, "prompt": [{"type": "text", "text": prompt}]}), 300, log)
print("prompt result:", json.dumps(r)[:300], f"({time.time() - t1:.1f}s)")
print("events:", json.dumps({k: v for k, v in events.items() if k != "text"})[:1200])
print("agent text:", events["text"][:600])
print("note.txt exists:", (ws / "note.txt").exists(), "| helpers.py:", (ws / "helpers.py").exists())
if (ws / "helpers.py").exists():
    print((ws / "helpers.py").read_text(encoding="utf-8")[:800])
print("stderr tail:", "".join(err_lines[-5:])[:600])
p.stdin.close()
p.terminate()
