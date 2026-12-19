"""io.read_csv — read a delimited text file into a table."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from statflow_core.data.io import detect_delimiter, detect_encoding, read_text_sample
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

    sep = params["delimiter"]
    if sep == "auto":
        sep = detect_delimiter(sample)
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
    ctx.extra["interpretation"] = ctx.interpret(n_rows=len(df), n_cols=df.shape[1])
    return {"table": df}
