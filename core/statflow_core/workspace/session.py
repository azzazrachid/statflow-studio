"""Workspace sessions: one Python console process per workspace, started on first use and stopped when idle.

The workspace folder (``<user data>/workspace/<id>``) holds the script, the tables loaded from nodes and,
when OpenCode is used, the agent's files. Stopping a console frees its memory; its variables are lost, as
when R or Python is restarted, and the panel says so.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from statflow_core.paths import user_data_dir

IDLE_SECONDS = 10 * 60
RUN_TIMEOUT = 300


def workspace_dir(ws_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "", ws_id)[:64] or "default"
    path = user_data_dir() / "workspace" / safe
    (path / ".statflow").mkdir(parents=True, exist_ok=True)
    return path


def kernel_command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--kernel"]
    return [sys.executable, "-m", "statflow_core", "--kernel"]


class KernelError(RuntimeError):
    pass


class Kernel:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.lock = threading.Lock()
        self.proc: subprocess.Popen[str] | None = None
        self.last_used = time.monotonic()
        self.started_at = 0.0

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _start(self) -> None:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = subprocess.Popen(
            kernel_command(),
            cwd=self.folder,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
            creationflags=flags,
        )
        self.started_at = time.monotonic()

    def request(self, msg: dict[str, Any], timeout: float = RUN_TIMEOUT) -> dict[str, Any]:
        with self.lock:
            started = not self.running
            if started:
                self._start()
            assert self.proc is not None and self.proc.stdin and self.proc.stdout
            self.last_used = time.monotonic()
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()
            box: dict[str, Any] = {}

            def read() -> None:
                assert self.proc is not None and self.proc.stdout
                box["line"] = self.proc.stdout.readline()

            reader = threading.Thread(target=read, daemon=True)
            reader.start()
            reader.join(timeout)
            if reader.is_alive() or not box.get("line"):
                self.stop()
                raise KernelError(
                    f"The code ran longer than {int(timeout)} s and the console was restarted."
                    if reader.is_alive()
                    else "The console stopped unexpectedly and was restarted."
                )
            self.last_used = time.monotonic()
            out: dict[str, Any] = json.loads(box["line"])
            out["restarted"] = started
            return out

    def stop(self) -> None:
        if self.proc is not None:
            try:
                if self.proc.stdin:
                    self.proc.stdin.close()
                self.proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                self.proc.kill()
            self.proc = None


class Manager:
    def __init__(self) -> None:
        self.kernels: dict[str, Kernel] = {}
        self.lock = threading.Lock()
        threading.Thread(target=self._reap, daemon=True, name="workspace-reaper").start()

    def kernel(self, ws_id: str) -> Kernel:
        with self.lock:
            if ws_id not in self.kernels:
                self.kernels[ws_id] = Kernel(workspace_dir(ws_id))
            return self.kernels[ws_id]

    def stop(self, ws_id: str) -> None:
        with self.lock:
            k = self.kernels.pop(ws_id, None)
        if k is not None:
            k.stop()

    def stop_all(self) -> None:
        for ws_id in list(self.kernels):
            self.stop(ws_id)

    def _reap(self) -> None:
        while True:
            time.sleep(30)
            now = time.monotonic()
            for k in list(self.kernels.values()):
                if k.running and now - k.last_used > IDLE_SECONDS and not k.lock.locked():
                    k.stop()  # frees memory; the next run starts a fresh console


MANAGER = Manager()
