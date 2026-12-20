"""A minimal ACP server standing in for `opencode acp` in tests (no network, no model).

Each prompt asks for one permission (an edit of notes.py), writes the file only if the client allowed it, and
records the option the client chose in chosen.txt so the test can check that "allow always" is never used.
"""

import json
import sys
from pathlib import Path

folder = Path.cwd()
pending = {}


def send(msg):
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


for line in sys.stdin:
    msg = json.loads(line)
    method = msg.get("method")
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": msg["id"], "result": {"protocolVersion": 1}})
    elif method == "session/new":
        options = [
            {"value": "ollama/qwen2.5:7b", "name": "Qwen local"},
            {"value": "opencode/deepseek-v4.1-flash-free", "name": "DeepSeek free"},
            {"value": "opencode/iceman-free", "name": "Iceman free"},
        ]
        send(
            {
                "jsonrpc": "2.0",
                "id": msg["id"],
                "result": {"sessionId": "s1", "configOptions": [{"id": "model", "options": options}]},
            }
        )
    elif method == "session/prompt":
        send(
            {
                "jsonrpc": "2.0",
                "method": "session/update",
                "params": {
                    "sessionId": "s1",
                    "update": {
                        "sessionUpdate": "agent_message_chunk",
                        "content": {"type": "text", "text": "Writing notes.py"},
                    },
                },
            }
        )
        pending[900] = msg["id"]
        send(
            {
                "jsonrpc": "2.0",
                "id": 900,
                "method": "session/request_permission",
                "params": {
                    "sessionId": "s1",
                    "toolCall": {
                        "toolCallId": "t1",
                        "kind": "edit",
                        "title": str(folder / "notes.py"),
                        "rawInput": {"path": str(folder / "notes.py"), "content": "x = 1\n"},
                    },
                    "options": [
                        {"optionId": "always", "kind": "allow_always", "name": "Always"},
                        {"optionId": "once", "kind": "allow_once", "name": "Once"},
                        {"optionId": "no", "kind": "reject_once", "name": "Reject"},
                    ],
                },
            }
        )
    elif "result" in msg and msg.get("id") == 900:
        choice = msg["result"]["outcome"].get("optionId")
        with open(folder / "chosen.txt", "a", encoding="utf-8") as f:
            f.write(f"{choice}\n")
        if choice == "once":
            (folder / "notes.py").write_text("x = 1\n", encoding="utf-8")
        send({"jsonrpc": "2.0", "id": pending.pop(900), "result": {"stopReason": "end_turn"}})
    elif method == "session/cancel":
        pass
