"""prep.recode — rule-based recoding: lists, inclusive ranges, else, missing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.data.meta import carry, set_meta
from statflow_core.nodes.types import NodeContext, NodeError

MISSING_WORDS = {"missing", "na", "nan", "sysmis", ""}


@dataclass
class Rule:
    values: list[Any]
    ranges: list[tuple[float, float]]
    target: Any
    is_else: bool = False


def _value(text: str) -> Any:
    t = text.strip().strip('"').strip("'")
    if t.lower() in MISSING_WORDS:
        return np.nan
    try:
        f = float(t)
    except ValueError:
        return t
    return int(f) if f.is_integer() and "." not in t else f


def _bound(text: str, default: float) -> float:
    t = text.strip().lower()
    if t in ("", "lowest", "lo", "min"):
        return -np.inf if default < 0 else default
    if t in ("highest", "hi", "max"):
        return np.inf
    try:
        return float(t)
    except ValueError as exc:
        raise NodeError(
            f"'{text.strip()}' is not a number.",
            why="Ranges need numbers, e.g. 18 : 25.",
            fix="Use numbers on both sides of ':'.",
            code="invalid_parameter",
        ) from exc


def parse_rules(text: str) -> list[Rule]:
    rules: list[Rule] = []
    for raw in text.replace(";", "\n").splitlines():
        line = raw.strip()
        if not line:
            continue
        if "=" not in line:
            raise NodeError(
                f"Cannot read the rule '{line}'.",
                why="A rule looks like: 1, 2 = low.",
                fix="Write 'old values = new value' on each line.",
                code="invalid_parameter",
            )
        left, right = line.rsplit("=", 1)
        target = _value(right)
        if left.strip().lower() in ("else", "other", "*"):
            rules.append(Rule([], [], target, is_else=True))
            continue
        values, ranges = [], []
        for part in left.split(","):
            part = part.strip()
            if not part:
                continue
            if ":" in part:
                lo, hi = part.split(":", 1)
                ranges.append((_bound(lo, -np.inf), _bound(hi, np.inf)))
            else:
                values.append(_value(part))
        rules.append(Rule(values, ranges, target))
    if not rules:
        raise NodeError(
            "No rule was given.",
            why="Recode needs at least one rule.",
            fix="Write e.g. 1, 2 = low.",
            code="missing_parameter",
        )
    return rules


def _matches(s: pd.Series, rule: Rule) -> pd.Series:
    m = pd.Series(False, index=s.index)
    as_text = s.astype("string")
    num = pd.to_numeric(s, errors="coerce") if not ptypes.is_numeric_dtype(s) else s.astype(float)
    for v in rule.values:
        if isinstance(v, float) and np.isnan(v):
            m |= s.isna()
        elif isinstance(v, int | float):
            m |= (num == v).fillna(False)
        else:
            m |= (as_text == str(v)).fillna(False)
    for lo, hi in rule.ranges:
        m |= ((num >= lo) & (num <= hi)).fillna(False)
    return m


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    col = params["column"]
    if col not in df.columns:
        raise NodeError(
            f"Variable '{col}' not found.",
            why="It is not in the incoming data.",
            fix="Pick the variable again.",
            code="unknown_column",
        )
    rules = parse_rules(params["rules"])
    s = df[col]
    result = pd.Series(np.nan if params["other"] == "missing" else None, index=s.index, dtype=object)
    done = pd.Series(False, index=s.index)
    for rule in rules:
        m = (~done) if rule.is_else else (_matches(s, rule) & ~done)
        result[m] = rule.target
        done |= m
    if params["other"] == "keep":
        result[~done] = s[~done].astype(object)
    else:
        result[~done] = np.nan
    targets = [r.target for r in rules]
    numeric_targets = all(isinstance(t, int | float) for t in targets) and (
        params["other"] == "missing" or ptypes.is_numeric_dtype(s)
    )
    if numeric_targets:
        out_s: pd.Series = pd.to_numeric(result, errors="coerce")
    else:
        out_s = result.where(result.notna(), None).map(
            lambda v: v if v is None or isinstance(v, str) else str(v)
        )
        if params["ordered"]:
            order = list(dict.fromkeys(str(t) for t in targets if not (isinstance(t, float) and np.isnan(t))))
            extra = [v for v in pd.unique(out_s.dropna()) if v not in order]
            out_s = pd.Series(pd.Categorical(out_s, categories=order + extra, ordered=True), index=s.index)
    name = params["new_name"].strip() or col
    out = carry(df, df.copy())
    changed = int((out_s.astype("string").fillna("<NA>") != s.astype("string").fillna("<NA>")).sum())
    out[name] = out_s
    if params["ordered"]:
        set_meta(out, measure={name: "ordinal"})
    ctx.extra["interpretation"] = ctx.interpret(
        changed=changed, column=col, new_name=params["new_name"].strip()
    )
    return {"table": out}
