"""The Python console process: `statflow-core --kernel` (`python -m statflow_core --kernel` in development).

It runs in its own process so that user code can never block or crash the engine, and it is stopped when idle
so its memory goes back to the system. The protocol is one JSON object per line on stdin and stdout:

    {"op": "run", "code": "..."}             -> {"ok", "stdout", "stderr", "error", "plots", "vars"}
    {"op": "load", "name": "df", "path": p}  -> loads a Parquet file written by the engine as a DataFrame
    {"op": "vars"} / {"op": "reset"} / {"op": "quit"}

Nothing here is a sandbox: the code runs with the user's rights, like code in RStudio or a terminal.
"""

from __future__ import annotations

import base64
import contextlib
import io
import json
import sys
import traceback
from typing import Any

HIDDEN = {"__builtins__", "__name__", "__doc__"}
MAX_TEXT = 200_000  # characters of output kept per run


def describe(value: Any) -> dict[str, Any]:
    """Name-independent summary for the variables panel: type, shape and a short preview (no full dumps)."""
    kind = type(value).__name__
    shape = ""
    preview = ""
    try:
        import pandas as pd

        if isinstance(value, pd.DataFrame):
            shape = f"{value.shape[0]} × {value.shape[1]}"
            preview = ", ".join(map(str, value.columns[:8])) + ("…" if value.shape[1] > 8 else "")
            return {"type": "DataFrame", "shape": shape, "preview": preview}
        if isinstance(value, pd.Series):
            return {"type": "Series", "shape": str(len(value)), "preview": str(value.dtype)}
    except ImportError:  # pragma: no cover - pandas ships with StatFlow
        pass
    if hasattr(value, "shape") and isinstance(getattr(value, "shape", None), tuple):
        shape = " × ".join(map(str, value.shape))
    elif isinstance(value, list | tuple | dict | set | str):
        shape = str(len(value))
    text = repr(value)
    preview = text if len(text) <= 80 else text[:77] + "…"
    return {"type": kind, "shape": shape, "preview": preview}


def variables(ns: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for name, value in ns.items():
        if name in HIDDEN or name.startswith("_") or callable(value) or type(value).__name__ == "module":
            continue
        out.append({"name": name, **describe(value)})
    return sorted(out, key=lambda v: v["name"].casefold())


def _plots() -> list[str]:
    if "matplotlib" not in sys.modules:
        return []
    import matplotlib.pyplot as plt

    images = []
    for num in plt.get_fignums():
        buf = io.BytesIO()
        plt.figure(num).savefig(buf, format="png", dpi=110, bbox_inches="tight")
        images.append(base64.b64encode(buf.getvalue()).decode())
    plt.close("all")
    return images


def run(code: str, ns: dict[str, Any]) -> dict[str, Any]:
    out, err = io.StringIO(), io.StringIO()
    error = None
    try:
        compiled = compile(code, "<workspace>", "exec")
    except SyntaxError as exc:
        return {
            "ok": False,
            "stdout": "",
            "stderr": "",
            "error": f"SyntaxError: {exc.msg} (line {exc.lineno})",
            "plots": [],
            "vars": variables(ns),
        }
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            exec(compiled, ns)
        except BaseException as exc:
            if isinstance(exc, KeyboardInterrupt):
                error = "Stopped."
            else:
                tb = traceback.extract_tb(exc.__traceback__)
                frames = [f for f in tb if f.filename == "<workspace>"]
                where = f" (line {frames[-1].lineno})" if frames else ""
                error = f"{type(exc).__name__}: {exc}{where}"
    return {
        "ok": error is None,
        "stdout": out.getvalue()[-MAX_TEXT:],
        "stderr": err.getvalue()[-MAX_TEXT:],
        "error": error,
        "plots": _plots(),
        "vars": variables(ns),
    }


def fresh_namespace() -> dict[str, Any]:
    return {"__name__": "__workspace__"}


def main() -> None:
    try:  # plots go to files, never to a window
        import matplotlib

        matplotlib.use("Agg")
    except ImportError:
        pass
    ns = fresh_namespace()
    stdout = sys.stdout
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        op = msg.get("op")
        if op == "run":
            reply = run(str(msg.get("code", "")), ns)
        elif op == "load":
            try:
                import pandas as pd

                ns[str(msg["name"])] = pd.read_parquet(msg["path"])
                reply = {"ok": True, "vars": variables(ns)}
            except Exception as exc:
                reply = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        elif op == "vars":
            reply = {"ok": True, "vars": variables(ns)}
        elif op == "reset":
            ns = fresh_namespace()
            reply = {"ok": True, "vars": []}
        elif op == "quit":
            break
        else:
            reply = {"ok": False, "error": f"unknown op {op!r}"}
        stdout.write(json.dumps(reply, default=str) + "\n")
        stdout.flush()
