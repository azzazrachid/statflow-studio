"""io.read_sqlite — read a table or a SELECT query from a SQLite file opened read-only."""

from __future__ import annotations

import sqlite3
from typing import Any
from urllib.parse import quote

import pandas as pd

from statflow_core.data.io import clean_columns, require_file
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    path = require_file(params["path"])
    uri = "file:" + quote(path.resolve().as_posix()) + "?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        raise NodeError(
            f"{path.name} could not be opened.",
            why=str(exc),
            fix="Check that it is a SQLite file.",
            code="read_error",
        ) from exc
    try:
        try:
            tables = [
                r[0]
                for r in con.execute(
                    "SELECT name FROM sqlite_master WHERE type IN ('table', 'view') "
                    "AND name NOT LIKE 'sqlite_%' ORDER BY name"
                )
            ]
        except sqlite3.DatabaseError as exc:
            raise NodeError(
                f"{path.name} is not a SQLite database.",
                why=str(exc),
                fix="Choose a .sqlite or .db file.",
                code="read_error",
            ) from exc
        query = params["query"].strip()
        if query:
            if not query.lower().lstrip("(").startswith(("select", "with")):
                raise NodeError(
                    "Only SELECT queries are allowed.",
                    why="The database is opened read-only.",
                    fix="Start the query with SELECT (or WITH).",
                    code="invalid_query",
                )
            source = "the query"
        else:
            table = params["table"] or (tables[0] if len(tables) == 1 else "")
            if not table:
                raise NodeError(
                    "Choose a table.",
                    why=f"The database has {len(tables)} tables: {', '.join(tables[:10]) or 'none'}.",
                    fix="Type the table name.",
                    code="missing_parameter",
                )
            if table not in tables:
                raise NodeError(
                    f"There is no table called '{table}'.",
                    why=f"Tables: {', '.join(tables[:10])}.",
                    fix="Type one of these names.",
                    code="unknown_table",
                )
            query = f'SELECT * FROM "{table.replace(chr(34), chr(34) * 2)}"'
            source = f"table '{table}'"
        try:
            df = pd.read_sql_query(query, con)
        except (sqlite3.Error, pd.errors.DatabaseError) as exc:
            raise NodeError(
                "The query failed.",
                why=str(exc).splitlines()[-1][:300],
                fix="Check the table and column names in the query.",
                code="query_error",
            ) from exc
    finally:
        con.close()
    df = clean_columns(df, ctx)
    ctx.extra["tables"] = tables
    ctx.extra["interpretation"] = ctx.interpret(rows=len(df), cols=df.shape[1], source=source)
    return {"table": df}
