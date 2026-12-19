"""Number-grounding validator (§9): every number in AI text must come from an executed node.

A number in the text is *grounded* when it equals, at the precision it is written with, a number from
(a) the outputs of executed nodes (report values, table cells), (b) declared derived values (row counts,
numbers of groups, confidence level, the significance level), or (c) the user's question and the column
labels. Integers from 0 to 10 are accepted as counting words ("two groups", "3 items"). Anything else is
ungrounded: the Guide regenerates once and then falls back to the deterministic template text.
Every interception is logged (thesis hypothesis H2).
"""

from __future__ import annotations

import dataclasses
import json
import math
import re
import time
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from typing import Any

import pandas as pd

from statflow_core import paths

# A number that is not part of an identifier (sat3, F1, wl_2) — optional sign, thousands, decimals, percent.
NUMBER = re.compile(
    r"(?<![\w.])(?P<cmp>[<>≤≥]=?\s*)?(?P<sign>[-−–]?)(?P<int>\d{1,3}(?:[ ,\u202f]\d{3})+|\d*)"
    r"(?:(?P<dot>[.,])(?P<dec>\d+))?(?P<pct>\s?%)?(?![\w])"
)
SMALL_INTEGERS = set(range(11))
ALWAYS = {95.0, 0.05, 5.0, 100.0, 99.0, 90.0}  # confidence levels and α


@dataclass
class NumberMention:
    text: str
    value: float
    decimals: int
    percent: bool = False
    comparison: str = ""


@dataclass
class GroundingResult:
    checked: int
    ungrounded: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.ungrounded

    def to_dict(self) -> dict[str, Any]:
        return {"checked": self.checked, "ungrounded": self.ungrounded, "ok": self.ok}


def extract_numbers(text: str) -> list[NumberMention]:
    out: list[NumberMention] = []
    for m in NUMBER.finditer(text):
        whole, dec = m.group("int") or "", m.group("dec") or ""
        if not whole and not dec:
            continue
        if m.group("dot") == "," and len(dec) == 3 and whole and not m.group("pct"):
            # "1,234" is a thousands separator, not a French decimal
            whole, dec = whole + dec, ""
        digits = re.sub(r"[ ,\u202f]", "", whole) or "0"
        try:
            value = float(f"{digits}.{dec}" if dec else digits)
        except ValueError:
            continue
        if m.group("sign"):
            value = -value
        out.append(
            NumberMention(
                text=m.group(0).strip(),
                value=value,
                decimals=len(dec),
                percent=bool(m.group("pct")),
                comparison=(m.group("cmp") or "").strip(),
            )
        )
    return out


def _numbers_in(obj: Any, into: set[float]) -> None:
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, int | float):
        if math.isfinite(float(obj)):
            into.add(float(obj))
        return
    if isinstance(obj, str):
        for n in extract_numbers(obj):
            into.add(n.value)
        return
    if isinstance(obj, dict):
        for v in obj.values():
            _numbers_in(v, into)
        return
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        # reports: values, tables and also the numbers already written in their template text
        for f in dataclasses.fields(obj):
            if f.name != "charts":
                _numbers_in(getattr(obj, f.name), into)
        return
    if isinstance(obj, pd.DataFrame):
        for col in obj.select_dtypes("number").columns[:50]:
            for v in obj[col].head(200).dropna().tolist():
                _numbers_in(v, into)
        into.add(float(len(obj)))
        into.add(float(obj.shape[1]))
        return
    if isinstance(obj, Iterable):
        for v in obj:
            _numbers_in(v, into)
        return
    try:
        _numbers_in(float(obj), into)
    except (TypeError, ValueError):
        return


def allowed_numbers(*sources: Any) -> set[float]:
    """Collect every number the AI is allowed to quote (node outputs, profile, question, labels)."""
    into: set[float] = set(ALWAYS)
    for s in sources:
        _numbers_in(s, into)
    # derived: absolute values and percentages of proportions
    extra = {abs(v) for v in into} | {v * 100 for v in into if -1 <= v <= 1}
    return into | extra


def _matches(m: NumberMention, allowed: set[float]) -> bool:
    if m.decimals == 0 and float(m.value).is_integer() and abs(m.value) in SMALL_INTEGERS:
        return True
    tol = 0.5 * 10 ** (-m.decimals) + 1e-9
    if m.comparison.startswith("<"):
        # "p < .001" is grounded when an output is below the bound
        return any(0 <= v < m.value + 1e-12 for v in allowed) or any(abs(v - m.value) <= tol for v in allowed)
    if m.comparison.startswith(">"):
        return any(v > m.value - 1e-12 for v in allowed)
    return any(abs(v - m.value) <= tol or abs(abs(v) - abs(m.value)) <= tol for v in allowed)


def validate(text: str, allowed: set[float]) -> GroundingResult:
    mentions = extract_numbers(text)
    bad = [m.text for m in mentions if not _matches(m, allowed)]
    return GroundingResult(checked=len(mentions), ungrounded=bad)


@dataclass
class Interception:
    provider: str
    model: str
    question: str
    text: str
    ungrounded: list[str]
    action: str  # regenerated | fallback
    time: float = field(default_factory=time.time)


def log_interception(item: Interception) -> None:
    """Append to the local interception log (never sent anywhere)."""
    try:
        folder = paths.user_data_dir() / "guide"
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "interceptions.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(item), ensure_ascii=False) + "\n")
    except OSError:
        pass
