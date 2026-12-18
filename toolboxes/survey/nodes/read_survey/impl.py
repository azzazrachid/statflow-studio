"""survey.read_survey — LimeSurvey / Kobo exports: drop technical columns, short names, coded answers."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from statflow_core.data.io import (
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


@dataclass
class ImportPlan:
    """Every transformation applied to the raw export (also used to write exported R / Python code)."""

    platform: str
    complete_only: bool = False
    incomplete: int = 0
    drop: list[str] = field(default_factory=list)
    rename: dict[str, str] = field(default_factory=dict)
    labels: dict[str, str] = field(default_factory=dict)
    numeric: list[str] = field(default_factory=list)  # final names converted with to_numeric
    answer_maps: dict[str, dict[str, int]] = field(default_factory=dict)  # final name -> {answer: code}
    value_labels: dict[str, dict[int, str]] = field(default_factory=dict)


def _unique(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for n in names:
        if n in seen:
            seen[n] += 1
            out.append(f"{n}_{seen[n]}")
        else:
            seen[n] = 1
            out.append(n)
    return out


def clean_raw(raw: pd.DataFrame) -> pd.DataFrame:
    data = raw.copy()
    data.columns = [str(c) for c in raw.columns]
    return data.replace({"": pd.NA, "N/A": pd.NA, "n/a": pd.NA})


def plan_import(raw: pd.DataFrame, params: dict[str, Any]) -> ImportPlan:
    data = clean_raw(raw)
    columns = list(data.columns)
    platform = params["platform"] if params["platform"] != "auto" else detect(columns)
    plan = ImportPlan(platform)
    if platform == "limesurvey" and "submitdate" in columns:
        plan.incomplete = int(data["submitdate"].isna().sum())
        plan.complete_only = bool(params["complete_only"])
        if plan.complete_only:
            data = data[data["submitdate"].notna()]
    id_col = ID_COLUMNS.get(platform)
    if params["drop_metadata"]:
        present = {short_name(c, platform)[0] for c in columns} | {
            (m.group(1) if (m := CODE_HEADER.match(c)) else c) for c in columns
        }
        plan.drop = [c for c in columns if c != id_col and is_meta(c, platform, present)]
    kept = [c for c in columns if c not in plan.drop]
    names = []
    for c in kept:
        if c == id_col:
            names.append("respondent")
            continue
        name, label = short_name(c, platform)
        names.append(name)
        if label:
            plan.labels[name] = label
        elif name != c:
            plan.labels[name] = c
    final = _unique([n or f"column_{i + 1}" for i, n in enumerate(names)])
    plan.rename = {old: new for old, new in zip(kept, final, strict=True) if old != new}
    for old, new in zip(kept, final, strict=True):
        s = data[old]
        numeric = pd.to_numeric(s, errors="coerce")
        if s.notna().sum() and numeric.notna().sum() == s.notna().sum():
            plan.numeric.append(new)
            continue
        if not params["convert_answers"]:
            continue
        codes = scale_codes(s)
        if codes and len(codes) >= 2:
            plan.answer_maps[new] = codes
            plan.value_labels[new] = scale_labels(codes)
            continue
        if platform == "limesurvey":
            values = [str(v) for v in s.dropna().unique()]
            matches = [LIME_ANSWER_CODE.match(v) for v in values]
            if len(values) >= 3 and all(matches):
                plan.answer_maps[new] = {
                    v: int(m.group(1)) for v, m in zip(values, matches, strict=True) if m
                }
    return plan


def apply_plan(raw: pd.DataFrame, plan: ImportPlan) -> pd.DataFrame:
    data = clean_raw(raw)
    if plan.complete_only:
        data = data[data["submitdate"].notna()]
    data = data.drop(columns=plan.drop).rename(columns=plan.rename).reset_index(drop=True)
    for c in plan.numeric:
        numeric = pd.to_numeric(data[c], errors="coerce")
        data[c] = numeric.astype("Int64") if (numeric.dropna() % 1 == 0).all() else numeric
    for c, mapping in plan.answer_maps.items():
        data[c] = data[c].map(mapping).astype("Int64")
    measure = {c: "ordinal" for c in plan.answer_maps}
    set_meta(data, labels=plan.labels, value_labels=plan.value_labels, measure=measure)
    return data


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
    plan = plan_import(raw, params)
    if plan.incomplete:
        ctx.warn(
            f"{plan.incomplete} incomplete response(s) (no submit date) were left out."
            if plan.complete_only
            else f"{plan.incomplete} response(s) are incomplete (no submit date)."
        )
    data = apply_plan(raw, plan)
    ctx.extra["interpretation"] = ctx.interpret(
        rows=len(data),
        columns=data.shape[1],
        platform_name=NAMES[plan.platform],
        dropped=len(plan.drop),
        converted=len(plan.answer_maps),
        path=str(path),
    )
    return {"table": data}
