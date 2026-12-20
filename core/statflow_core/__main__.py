"""Sidecar entry point: `statflow-core --port 0`.

Protocol with the desktop shell (ADR 0004):
- binds 127.0.0.1 on the requested port (0 = any free port) and prints `STATFLOW_READY port=<n>`;
- requires the `X-StatFlow-Token` header when STATFLOW_TOKEN is set;
- with --exit-on-stdin-eof, exits as soon as the parent closes stdin (or dies), so no orphan process stays.
"""

from __future__ import annotations

import argparse
import logging
import os
import socket
import sys
import threading


def _watch_stdin() -> None:
    try:
        while sys.stdin.read(1024):
            pass
    except Exception:
        pass
    try:  # consoles and the coding agent are child processes: stop them with the engine
        from statflow_core.workspace.agent import AGENTS
        from statflow_core.workspace.session import MANAGER

        MANAGER.stop_all()
        for ws_id in list(AGENTS.sessions):
            AGENTS.stop(ws_id)
    except Exception:
        pass
    os._exit(0)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="statflow-core", description="StatFlow Studio core engine")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--exit-on-stdin-eof", action="store_true")
    parser.add_argument("--log-level", default="warning")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--kernel", action="store_true", help="run the code workspace's Python console")
    args = parser.parse_args(argv)

    if args.kernel:
        from statflow_core.workspace.kernel import main as kernel_main

        kernel_main()
        return

    from statflow_core import __version__

    if args.version:
        print(__version__)
        return

    import uvicorn

    from statflow_core.api.app import create_app

    logging.basicConfig(level=args.log_level.upper())
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((args.host, args.port))
    port = sock.getsockname()[1]

    app = create_app()
    if args.exit_on_stdin_eof:
        threading.Thread(target=_watch_stdin, daemon=True).start()

    print(f"STATFLOW_READY port={port}", flush=True)
    config = uvicorn.Config(app, log_level=args.log_level, access_log=False, log_config=None)
    uvicorn.Server(config).run(sockets=[sock])


if __name__ == "__main__":
    main()
