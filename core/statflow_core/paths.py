"""Locate bundled resources (toolboxes, sample data) and the per-user data directory.

Works in three situations: a source checkout, an installed wheel, and a PyInstaller-frozen sidecar.
Never hard-codes paths; handles spaces and non-ASCII characters (pathlib everywhere).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _frozen_root() -> Path | None:
    meipass = getattr(sys, "_MEIPASS", None)
    return Path(meipass) if meipass else None


def resource_root() -> Path:
    """Directory that contains `toolboxes/` and `sample_data/`."""
    env = os.environ.get("STATFLOW_RESOURCE_ROOT")
    if env:
        return Path(env)
    frozen = _frozen_root()
    if frozen is not None:
        return frozen
    # source checkout: core/statflow_core/paths.py -> repo root
    return Path(__file__).resolve().parents[2]


def toolbox_dirs() -> list[Path]:
    """Built-in toolboxes, the user's custom nodes, and extra plugin directories from STATFLOW_PLUGIN_PATH."""
    dirs = [resource_root() / "toolboxes", custom_toolbox_dir()]
    extra = os.environ.get("STATFLOW_PLUGIN_PATH", "")
    dirs += [Path(p) for p in extra.split(os.pathsep) if p]
    return [d for d in dirs if d.is_dir()]


def custom_toolbox_dir() -> Path:
    """Custom nodes made with "Edit as custom node" (layout: <dir>/custom/nodes/<name>/)."""
    return user_data_dir() / "toolboxes"


def core_source_root() -> Path:
    """Folder holding the statflow_core sources shown in the code inspector. The frozen engine runs bytecode
    compiled from these same files, which the build copies next to it (build_sidecar.py)."""
    frozen = _frozen_root()
    if frozen is not None:
        return frozen / "core_src"
    return Path(__file__).resolve().parents[1]


def sample_data_dir() -> Path:
    return resource_root() / "sample_data"


def knowledge_dir() -> Path:
    """methods.yaml, assumptions.yaml, pitfalls.yaml and glossary.<lang>.yaml (ADR 0014)."""
    return resource_root() / "knowledge"


def templates_dir() -> Path:
    """Ready-made workflows (*.sflow) shown on the home screen."""
    return resource_root() / "templates"


def hub_dir() -> Path:
    """The bundled StatFlow Hub index (official workflow packages)."""
    return resource_root() / "hub"


def personal_templates_dir() -> Path:
    """Templates the user saved ("Save as template"); writable, per user."""
    return user_data_dir() / "templates"


def user_data_dir() -> Path:
    """Per-user writable directory (uploads, cache).

    On Windows this is %LOCALAPPDATA%\\org.statflow.studio — deliberately *not* the installation folder
    (%LOCALAPPDATA%\\StatFlow Studio), so uninstalling or updating never deletes user data. The desktop
    shell writes its logs to the same folder (Tauri identifier org.statflow.studio).
    """
    env = os.environ.get("STATFLOW_DATA_DIR")
    if env:
        base = Path(env)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "org.statflow.studio"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "StatFlow Studio"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "statflow-studio"
    base.mkdir(parents=True, exist_ok=True)
    return base
