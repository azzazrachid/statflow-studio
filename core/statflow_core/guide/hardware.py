"""Local models (brief §3.1): what this computer can run, how big a model is before downloading it, and the
download itself with progress.

Memory is read from the operating system; the graphics memory from ``nvidia-smi`` when an NVIDIA card is
present (other cards are reported as unknown rather than guessed). Download sizes come from the Ollama
registry manifest, so the user sees the exact size before confirming.

Fit rule (a stated heuristic, shown in the interface): a model runs comfortably when its file size × 1.2 plus
1.5 GB of working memory fits in the graphics memory, or else in 70 % of the computer's memory (then it
runs on the processor, more slowly).
"""

from __future__ import annotations

import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from functools import lru_cache
from typing import Any

from statflow_core.guide.providers import DEFAULT_OLLAMA_URL, ProviderError

GB = 1024**3
REGISTRY = "https://registry.ollama.ai/v2"
OVERHEAD_FACTOR = 1.2
WORKING_GB = 1.5
RAM_SHARE = 0.7
# models suggested for StatFlow's tool-driven assistant, smallest first (all accept tools in Ollama)
SUGGESTED = ["qwen2.5:1.5b", "qwen2.5:3b", "llama3.2:3b", "qwen2.5:7b", "llama3.1:8b", "qwen2.5:14b"]


def total_ram() -> int | None:
    """Installed memory in bytes."""
    try:
        if sys.platform == "win32":

            class MemoryStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(MemoryStatus)
            kernel32 = ctypes.WinDLL("kernel32")
            if kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullTotalPhys)
            return None
        if sys.platform == "darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=5)
            return int(out.stdout.strip())
        return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return None


def gpus() -> list[dict[str, Any]]:
    """NVIDIA graphics cards with their memory; an empty list when none is found."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        out = subprocess.run(
            [exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return []
    cards = []
    for line in out.stdout.splitlines():
        name, _, mib = line.rpartition(",")
        if name and mib.strip().isdigit():
            cards.append({"name": name.strip(), "vram": int(mib.strip()) * 1024 * 1024})
    return cards


@lru_cache(maxsize=1)
def detect() -> dict[str, Any]:
    cards = gpus()
    return {
        "ram": total_ram(),
        "gpus": cards,
        "vram": max((c["vram"] for c in cards), default=None),
        "cpu": platform.processor() or platform.machine(),
        "cores": os.cpu_count(),
        "apple_silicon": sys.platform == "darwin" and platform.machine() == "arm64",
    }


def fits(size: int, hw: dict[str, Any]) -> str:
    """``gpu`` (runs on the graphics card), ``cpu`` (runs, more slowly), ``no`` or ``unknown``."""
    need = size * OVERHEAD_FACTOR + WORKING_GB * GB
    if hw.get("apple_silicon") and hw.get("ram"):  # unified memory
        return "gpu" if need <= hw["ram"] * RAM_SHARE else "no"
    if hw.get("vram") and need <= hw["vram"]:
        return "gpu"
    if hw.get("ram"):
        return "cpu" if need <= hw["ram"] * RAM_SHARE else "no"
    return "unknown"


def _split(name: str) -> tuple[str, str]:
    model, _, tag = name.partition(":")
    return model, tag or "latest"


_SIZES: dict[str, int] = {}


def registry_size(name: str, timeout: float = 10) -> int:
    """Download size in bytes, from the Ollama registry manifest (sum of its layers)."""
    if name in _SIZES:
        return _SIZES[name]
    model, tag = _split(name)
    path = model if "/" in model else f"library/{model}"
    url = f"{REGISTRY}/{path}/manifests/{tag}"
    req = urllib.request.Request(
        url, headers={"Accept": "application/vnd.docker.distribution.manifest.v2+json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            manifest = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ProviderError(f"No model named '{name}' in the Ollama library.", "model_missing") from exc
        raise ProviderError(f"The Ollama library answered {exc.code}.", "error", "retry") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise ProviderError(
            "The Ollama library could not be reached (offline?).", "offline", "retry"
        ) from exc
    size = sum(int(layer.get("size", 0)) for layer in manifest.get("layers", []))
    size += int((manifest.get("config") or {}).get("size", 0))
    _SIZES[name] = size
    return size


def local_models(url: str = DEFAULT_OLLAMA_URL) -> dict[str, dict[str, Any]]:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return {}
    return {m["name"]: m for m in data.get("models", [])}


def recommendations(url: str = DEFAULT_OLLAMA_URL, online: bool = True) -> dict[str, Any]:
    """Suggested local models with their size (local or from the registry) and whether they fit."""
    hw = detect()
    installed = local_models(url)
    rows = []
    for name in SUGGESTED:
        local = installed.get(name)
        size: int | None = int(local["size"]) if local else None
        if size is None and online:
            try:
                size = registry_size(name, timeout=5)
            except ProviderError:
                size = None
        rows.append(
            {
                "name": name,
                "installed": local is not None,
                "size": size,
                "fits": fits(size, hw) if size else "unknown",
            }
        )
    # an installed model that fits first (no download), else the largest that fits on the graphics card,
    # else the largest that fits in memory
    ranked = [r for r in reversed(rows) if r["fits"] in ("gpu", "cpu")]
    best = next((r["name"] for r in ranked if r["installed"]), None) or next(
        (r["name"] for kind in ("gpu", "cpu") for r in ranked if r["fits"] == kind), None
    )
    return {
        "hardware": hw,
        "models": rows,
        "recommended": best,
        "ollama_running": bool(installed) or _ollama_up(url),
        "rule": {"factor": OVERHEAD_FACTOR, "working_gb": WORKING_GB, "ram_share": RAM_SHARE},
    }


def _ollama_up(url: str) -> bool:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/version", timeout=3):
            return True
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def pull(
    name: str, url: str = DEFAULT_OLLAMA_URL, cancel: threading.Event | None = None
) -> Iterator[dict[str, Any]]:
    """Download a model through the local Ollama, yielding ``{status, completed, total}`` progress."""
    body = json.dumps({"model": name, "stream": True}).encode("utf-8")
    req = urllib.request.Request(
        url.rstrip("/") + "/api/pull", data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            for raw in resp:
                if cancel is not None and cancel.is_set():
                    yield {"status": "cancelled"}
                    return
                line = raw.decode("utf-8", "replace").strip()
                if not line:
                    continue
                event = json.loads(line)
                if event.get("error"):
                    yield {"status": "error", "error": str(event["error"])}
                    return
                yield {
                    "status": str(event.get("status", "")),
                    "completed": event.get("completed"),
                    "total": event.get("total"),
                }
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        yield {"status": "error", "error": f"Ollama is not reachable at {url}: {exc}"}
