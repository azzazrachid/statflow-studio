"""survey.read_survey — LimeSurvey / Kobo exports: drop technical columns, short names, coded answers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from statflow_core.data.io import (
    clean_columns,
    detect_delimiter,
    detect_encoding,
    friendly_read_error,
    read_text_sample,
    require_file,
)
from statflow_core.data.meta import set_meta
from statflow_core.data.scales import scale_codes, scale_labels
from statflow_core.nodes.types import NodeContext, NodeError

NAMES = {"limesurvey": "LimeSurvey", "kobo": "KoboToolbox", "other": "survey"}
LIME_META = {
    "submitdate",
    "lastpage",
    "startlanguage",
    "seed",
    "startdate",
    "datestamp",
    "ipaddr",
    "refurl",
    "token",
    "interviewtime",
}
KOBO_META = {
    "start",
    "end",
    "today",
    "deviceid",
    "subscriberid",
    "simserial",
    "phonenumber",
    "username",
    "audit",
    "_id",
    "_uuid",
    "_submission_time",
    "_validation_status",
    "_notes",
    "_status",
    "_submitted_by",
    "__version__",
    "_tags",
    "_xform_id_string",
    "_attachments",
    "_geolocation",
    "meta/instanceid",
    "formhub/uuid",
    "meta/deprecatedid",
    "meta/rootuuid",
}
ID_COLUMNS = {"limesurvey": "id", "kobo": "_index"}
CODE_HEADER = re.compile(r"^([A-Za-z][A-Za-z0-9_]*(?:\[[^\]]+\])*)\.\s+(.+)$")
LIME_ANSWER_CODE = re.compile(r"^A?O?0*([1-9][0-9]?)$")


def read_any(path: Path) -> pd.DataFrame:
    try:
        if path.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
            return pd.read_excel(path, dtype=object)
        encoding = detect_encoding(path)
        sep = detect_delimiter(read_text_sample(path, encoding))
        return pd.read_csv(path, sep=sep, encoding=encoding, dtype=str, keep_default_na=False)
    except Exception as exc:
        raise friendly_read_error(path, exc, "a survey export") from exc


def detect(columns: list[str]) -> str:
    low = {c.casefold() for c in columns}
    if low & {"_uuid", "_submission_time", "_index"}:
        return "kobo"
    if len(low & {"submitdate", "lastpage", "startlanguage", "seed"}) >= 2 or any("[sq" in c for c in low):
        return "limesurvey"
    return "other"


def is_meta(name: str, platform: str, columns: set[str]) -> bool:
    low = name.casefold()
    if platform == "limesurvey":
        # timing columns: groupTime123, and "<question>Time" next to the question itself
        return (
            low in LIME_META
            or bool(re.fullmatch(r"groupTime\d+", name))
            or (name.endswith("Time") and name[:-4] in columns)
        )
    if platform == "kobo":
        return low in KOBO_META or low.startswith(("_", "meta/", "formhub/"))
    return False


def short_name(header: str, platform: str) -> tuple[str, str]:
    """(variable name, question text) from an export header."""
    h = header.strip()
    m = CODE_HEADER.match(h)
    label = ""
    if m:
        h, label = m.group(1), m.group(2).strip()
    if platform == "kobo" and "/" in h:
        h = h.rsplit("/", 1)[1]
    h = re.sub(r"\[([^\]]+)\]", r"_\1", h)
    return h, label


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    path = require_file(params["path"])
    raw = read_any(path)
    if raw.empty:
        raise NodeError(
            "The export contains no responses.",
            why=f"{path.name} has only a header row.",
            fix="Export the responses again.",
            code="empty_file",
        )
    columns = [str(c) for c in raw.columns]
    platform = params["platform"] if params["platform"] != "auto" else detect(columns)
    data = raw.copy()
    data.columns = columns
    data = data.replace({"": pd.NA, "N/A": pd.NA, "n/a": pd.NA})

    if params["complete_only"] and platform == "limesurvey" and "submitdate" in data.columns:
        incomplete = int(data["submitdate"].isna().sum())
        data = data[data["submitdate"].notna()]
        if incomplete:
            ctx.warn(f"{incomplete} incomplete response(s) (no submit date) were left out.")
    elif platform == "limesurvey" and "submitdate" in data.columns and data["submitdate"].isna().any():
        ctx.warn(f"{int(data['submitdate'].isna().sum())} response(s) are incomplete (no submit date).")

    id_col = ID_COLUMNS.get(platform)
    dropped = []
    if params["drop_metadata"]:
        present = {short_name(c, platform)[0] for c in data.columns} | {
            (m.group(1) if (m := CODE_HEADER.match(c)) else c) for c in data.columns
        }
        dropped = [c for c in data.columns if c != id_col and is_meta(c, platform, present)]
        data = data.drop(columns=dropped)
    renames: dict[str, str] = {}
    labels: dict[str, str] = {}
    for c in data.columns:
        if c == id_col:
            renames[c] = "respondent"
            continue
        name, label = short_name(c, platform)
        renames[c] = name
        if label:
            labels[name] = label
        elif name != c:
            labels[name] = c
    data = data.rename(columns=renames)
    data = clean_columns(data, ctx)
    data = data.reset_index(drop=True)

    converted = []
    value_labels: dict[str, dict[Any, str]] = {}
    measure: dict[str, str] = {}
    for c in data.columns:
        s = data[c]
        numeric = pd.to_numeric(s, errors="coerce")
        if s.notna().sum() and numeric.notna().sum() == s.notna().sum():
            data[c] = numeric.astype("Int64") if (numeric.dropna() % 1 == 0).all() else numeric
            continue
        if not params["convert_answers"]:
            continue
        codes = scale_codes(s)
        if codes and len(codes) >= 2:
            data[c] = s.map(codes).astype("Int64")
            value_labels[c] = scale_labels(codes)
            measure[c] = "ordinal"
            converted.append(c)
            continue
        if platform == "limesurvey":
            values = [str(v) for v in s.dropna().unique()]
            matches = [LIME_ANSWER_CODE.match(v) for v in values]
            if values and all(matches) and len(values) >= 3:
                mapping = {v: int(m.group(1)) for v, m in zip(values, matches, strict=True) if m}
                data[c] = s.map(mapping).astype("Int64")
                measure[c] = "ordinal"
                converted.append(c)
    set_meta(data, labels=labels, value_labels=value_labels, measure=measure)
    ctx.extra["interpretation"] = ctx.interpret(
        rows=len(data),
        columns=data.shape[1],
        platform_name=NAMES[platform],
        dropped=len(dropped),
        converted=len(converted),
        path=str(path),
    )
    return {"table": data}
