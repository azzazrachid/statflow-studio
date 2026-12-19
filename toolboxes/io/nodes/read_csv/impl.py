"""io.read_csv — read a delimited text file into a table."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from statflow_core.data.io import detect_delimiter, detect_encoding, read_text_sample
from statflow_core.graph.hashing import file_fingerprint
from statflow_core.nodes.types import NodeContext, NodeError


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
        encoding = detect_encoding(path)
    try:
        sample = read_text_sample(path, encoding)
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

    skip = int(params.get("skip_rows") or 0)
    sep = params["delimiter"]
    if sep == "auto":  # detect on the lines that will be read (titles above the header can mislead)
        sep = detect_delimiter("\n".join(sample.splitlines()[skip:]) if skip else sample)
    decimal = params["decimal"]
    if sep == decimal:
        raise NodeError(
            "Separator and decimal mark are the same character.",
            why=f"Both are '{sep}', so numbers and columns cannot be told apart.",
            fix="Set the separator to ';' when the decimal mark is ','.",
            code="ambiguous_format",
        )
    codes = parse_codes(params.get("missing_codes") or "")
    options: dict[str, Any] = {"sep": sep, "decimal": decimal, "encoding": encoding}
    if skip:
        options["skiprows"] = skip
    try:
        df = pd.read_csv(path, **options, **({"na_values": codes} if codes else {}))
        n_coded = (
            int(df.isna().to_numpy().sum() - pd.read_csv(path, **options).isna().to_numpy().sum())
            if codes
            else 0
        )
    except pd.errors.EmptyDataError as exc:
        raise NodeError(
            f"Nothing is left after skipping {skip} line(s).",
            why=f"{path.name} has no column names or rows after them.",
            fix="Lower 'Lines to skip at the top'.",
            code="empty_file",
        ) from exc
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
    st = path.stat()
    ctx.extra["file"] = {  # shown as the file's fingerprint: re-running on a changed file is visible
        "name": path.name,
        "size_bytes": st.st_size,
        "modified": datetime.fromtimestamp(st.st_mtime, tz=UTC).isoformat(timespec="seconds"),
        "sha256": file_fingerprint(path),
    }
    if n_coded:
        ctx.extra["missing_codes"] = {"codes": codes, "n": n_coded}
    ctx.extra["interpretation"] = ctx.interpret(n_rows=len(df), n_cols=df.shape[1], n_coded=n_coded)
    return {"table": df}


def parse_codes(text: str) -> list[str]:
    """'-99, 999 , n/a' → ['-99', '999', 'n/a'] (pandas matches them as text and as numbers)."""
    return [c.strip() for c in text.split(",") if c.strip()]
