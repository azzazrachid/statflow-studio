"""io.read_csv — read a delimited text file into a table."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError

FRENCH_CHARS = set("àâäçéèêëîïôöùûüÿœæÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸŒÆ«»€’“”–—°")
CANDIDATE_DELIMITERS = ",;\t|"


def _read_text_sample(path: Path, encoding: str, size: int = 64 * 1024) -> str:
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


def _detect_encoding(path: Path) -> str:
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


def _detect_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=CANDIDATE_DELIMITERS).delimiter
    except csv.Error:
        first = sample.splitlines()[0] if sample else ""
        counts = {d: first.count(d) for d in CANDIDATE_DELIMITERS}
        best = max(counts, key=lambda d: counts[d])
        return best if counts[best] > 0 else ","


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    path = Path(params["path"])
    if not path.is_file():
        raise NodeError(
            f"File not found: {path.name}",
            why=f"There is no file at {path}.",
            fix="Choose the file again with the File button.",
            code="file_not_found",
        )
    encoding = params["encoding"]
    if encoding == "auto":
        encoding = _detect_encoding(path)
    try:
        sample = _read_text_sample(path, encoding)
    except UnicodeDecodeError as exc:
        raise NodeError(
            "The file's text encoding does not match.",
            why=f"It cannot be read as {encoding}.",
            fix="Set 'Text encoding' to auto.",
            code="encoding_error",
        ) from exc
    if not sample.strip():
        raise NodeError(
            "The file is empty.",
            why=f"{path.name} contains no data.",
            fix="Choose another file.",
            code="empty_file",
        )

    sep = params["delimiter"]
    if sep == "auto":
        sep = _detect_delimiter(sample)
    decimal = params["decimal"]
    if sep == decimal:
        raise NodeError(
            "Separator and decimal mark are the same character.",
            why=f"Both are '{sep}', so numbers and columns cannot be told apart.",
            fix="Set the separator to ';' when the decimal mark is ','.",
            code="ambiguous_format",
        )
    try:
        df = pd.read_csv(path, sep=sep, decimal=decimal, encoding=encoding)
    except pd.errors.ParserError as exc:
        raise NodeError(
            "Some rows have a different number of columns.",
            why=str(exc).splitlines()[0],
            fix="Check the separator setting, or open the file in a text editor to find the broken line.",
            code="parse_error",
        ) from exc

    if df.shape[1] == 1 and sep == ",":
        ctx.warn("Only one column was found. If your file uses ';' as separator, set Separator to ';'.")
    dupes = [c for c in df.columns if "." in str(c) and str(c).rsplit(".", 1)[0] in df.columns]
    if dupes:
        ctx.warn(f"Duplicate column names were renamed: {', '.join(map(str, dupes))}.")
    if encoding not in ("utf-8-sig", "utf-8"):
        ctx.warn(f"The file was read with the {encoding} encoding.")
    ctx.extra["detected"] = {"delimiter": sep, "encoding": encoding}
    return {"table": df}
