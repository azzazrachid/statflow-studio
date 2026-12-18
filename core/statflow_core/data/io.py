"""Helpers shared by the data readers (io toolbox)."""

from __future__ import annotations

import csv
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


FRENCH_CHARS = set("àâäçéèêëîïôöùûüÿœæÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸŒÆ«»€’“”–—°")
CANDIDATE_DELIMITERS = ",;\t|"


def read_text_sample(path: Path, encoding: str, size: int = 64 * 1024) -> str:
    with open(path, encoding=encoding) as fh:
        return fh.read(size)


def _plausibility(text: str, encoding: str) -> float:
    """Share of non-ASCII characters that look like real French (cp1252) or Arabic (cp1256) text."""
    non_ascii = [c for c in text if ord(c) > 127]
    if not non_ascii:
        return 1.0
    if encoding == "cp1256":
        good = sum(1 for c in non_ascii if "\u0600" <= c <= "\u06ff" or c in "«»€’“”–—")
    else:
        good = sum(1 for c in non_ascii if c in FRENCH_CHARS)
    return good / len(non_ascii)


def detect_encoding(path: Path) -> str:
    raw = path.read_bytes()[: 1 << 20]
    try:
        raw.decode("utf-8")
        return "utf-8-sig"
    except UnicodeDecodeError as exc:
        if exc.start > len(raw) - 4:  # sample cut inside a multi-byte character
            return "utf-8-sig"
    scores: dict[str, float] = {}
    for enc in ("cp1252", "cp1256"):
        try:
            scores[enc] = _plausibility(raw.decode(enc), enc)
        except UnicodeDecodeError:
            continue
    if not scores:
        return "latin-1"  # never fails; every byte maps to a character
    return max(scores, key=lambda e: (scores[e], e == "cp1252"))


def detect_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=CANDIDATE_DELIMITERS).delimiter
    except csv.Error:
        first = sample.splitlines()[0] if sample else ""
        counts = {d: first.count(d) for d in CANDIDATE_DELIMITERS}
        best = max(counts, key=lambda d: counts[d])
        return best if counts[best] > 0 else ","
