"""Helpers shared by the data readers (io toolbox)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError


def require_file(value: str) -> Path:
    path = Path(value)
    if not path.is_file():
        raise NodeError(
            f"File not found: {path.name}",
            why=f"There is no file at {path}.",
            fix="Choose the file again with the File button.",
            code="file_not_found",
        )
    if path.stat().st_size == 0:
        raise NodeError(
            "The file is empty.",
            why=f"{path.name} contains no data.",
            fix="Choose another file.",
            code="empty_file",
        )
    return path


def clean_columns(df: pd.DataFrame, ctx: NodeContext) -> pd.DataFrame:
    """Column names as unique, trimmed strings; blank names become column_1, column_2 …"""
    names: list[str] = []
    seen: dict[str, int] = {}
    renamed = []
    for i, c in enumerate(df.columns):
        name = "" if c is None or (isinstance(c, float) and pd.isna(c)) else str(c).strip()
        if not name or name.startswith("Unnamed:"):
            name = f"column_{i + 1}"
        base = name
        if name in seen:
            seen[base] += 1
            name = f"{base}_{seen[base]}"
            renamed.append(base)
        else:
            seen[name] = 1
        names.append(name)
    if renamed:
        ctx.warn(f"Duplicate column names were made unique: {', '.join(sorted(set(renamed)))}.")
    out = df.copy()
    out.columns = names
    out.attrs = df.attrs
    return out


def friendly_read_error(path: Path, exc: Exception, what: str) -> NodeError:
    return NodeError(
        f"{path.name} could not be read as {what}.",
        why=str(exc).splitlines()[0][:300] if str(exc) else type(exc).__name__,
        fix=f"Check that the file is a valid {what} file (open it in its program and save it again).",
        code="read_error",
    )
