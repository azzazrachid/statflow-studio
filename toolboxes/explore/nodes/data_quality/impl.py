"""explore.data_quality — Data Quality Score (0–100) with issues and fix nodes (ADR 0013).

Components (each 0–1) and weights:
- completeness (30): 1 − share of missing cells
- uniqueness (15): 1 − share of duplicate rows
- validity (20): 1 − share of columns whose type looks wrong (numbers or dates stored as text)
- consistency (15): 1 − share of text columns with labels that differ only by case or spaces
- plausibility (10): 1 − share of numeric values beyond 3 × IQR (capped by column)
- structure (10): 1 − share of empty or constant columns
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.nodes.types import NodeContext
from statflow_core.stats.report import Check, Table

WEIGHTS = {
    "completeness": 30,
    "uniqueness": 15,
    "validity": 20,
    "consistency": 15,
    "plausibility": 10,
    "structure": 10,
}
SEVERITY_ORDER = {"red": 0, "amber": 1, "green": 2}
# Ordered answer scales (lower case), en / fr / ar. A text column using only these words is probably ordinal.
ORDINAL_SCALES = [
    ["very low", "low", "medium", "high", "very high"],
    ["never", "rarely", "sometimes", "often", "always"],
    ["strongly disagree", "disagree", "neutral", "agree", "strongly agree"],
    ["very dissatisfied", "dissatisfied", "neutral", "satisfied", "very satisfied"],
    ["poor", "fair", "good", "very good", "excellent"],
    ["très faible", "faible", "moyen", "élevé", "très élevé"],
    ["jamais", "rarement", "parfois", "souvent", "toujours"],
    ["pas du tout d'accord", "pas d'accord", "neutre", "d'accord", "tout à fait d'accord"],
    ["منخفض جدا", "منخفض", "متوسط", "مرتفع", "مرتفع جدا"],
    ["أبدا", "نادرا", "أحيانا", "غالبا", "دائما"],
]


CHECK_TITLES = {
    "missing": "Missing values",
    "duplicates": "Duplicate rows",
    "numbers_as_text": "Numbers stored as text",
    "dates_as_text": "Dates stored as text",
    "inconsistent_labels": "Inconsistent labels",
    "ordered_scale": "Possible ordered scale",
    "extreme_values": "Extreme values",
    "useless_column": "Column without information",
}


def _ordinal_order(s: pd.Series) -> list[str]:
    if ptypes.is_numeric_dtype(s) or (isinstance(s.dtype, pd.CategoricalDtype) and s.dtype.ordered):
        return []
    values = [str(v) for v in s.dropna().unique()]
    if not 2 < len(values) <= 7:
        return []
    low = {v.strip().casefold(): v for v in values}
    for scale in ORDINAL_SCALES:
        if set(low) <= set(scale):
            return [low[w] for w in scale if w in low]
    return []


def _numeric_text(s: pd.Series) -> bool:
    if (
        ptypes.is_numeric_dtype(s)
        or ptypes.is_datetime64_any_dtype(s)
        or isinstance(s.dtype, pd.CategoricalDtype)
    ):
        return False
    valid = s.dropna().astype(str).str.strip()
    valid = valid[valid != ""]
    if len(valid) < 3:
        return False
    conv = pd.to_numeric(
        valid.str.replace(",", ".", regex=False).str.replace(" ", "", regex=False), errors="coerce"
    )
    return bool(conv.notna().mean() >= 0.9)


def _date_text(s: pd.Series) -> bool:
    if ptypes.is_numeric_dtype(s) or ptypes.is_datetime64_any_dtype(s):
        return False
    valid = s.dropna().astype(str).str.strip()
    if len(valid) < 3 or not valid.str.contains(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}").mean() >= 0.9:
        return False
    return bool(pd.to_datetime(valid, errors="coerce", dayfirst=True, format="mixed").notna().mean() >= 0.9)


def _variants(s: pd.Series) -> list[list[str]]:
    if ptypes.is_numeric_dtype(s) or ptypes.is_datetime64_any_dtype(s):
        return []
    values = pd.Series(s.dropna().astype(str).unique())
    if len(values) > 200 or len(values) < 2:
        return []
    key = values.str.strip().str.replace(r"\s+", " ", regex=True).str.casefold()
    groups = values.groupby(key).agg(list)
    return [sorted(g) for g in groups if len(g) > 1]


def assess(df: pd.DataFrame) -> tuple[dict[str, float], list[dict[str, Any]]]:
    n_rows, n_cols = df.shape
    issues: list[dict[str, Any]] = []
    cells = n_rows * n_cols or 1
    missing_cells = int(df.isna().sum().sum())
    completeness = 1 - missing_cells / cells
    for c in df.columns:
        m = int(df[c].isna().sum())
        if m:
            share = m / n_rows
            issues.append(
                {
                    "check": "missing",
                    "column": str(c),
                    "count": m,
                    "severity": "red" if share > 0.2 else "amber",
                    "problem": f"{m} missing value(s) in {c} ({share * 100:.1f}%).",
                    "fix": {
                        "node": "prep.missing_values",
                        "label": "Handle missing values",
                        "params": {"columns": [str(c)], "strategy": "drop_rows"},
                    },
                }
            )
    dups = int(df.duplicated().sum())
    uniqueness = 1 - dups / n_rows if n_rows else 1.0
    if dups:
        issues.append(
            {
                "check": "duplicates",
                "column": "",
                "count": dups,
                "severity": "amber",
                "problem": f"{dups} row(s) are exact copies of another row.",
                "fix": {"node": "prep.remove_duplicates", "label": "Remove duplicate rows", "params": {}},
            }
        )
    invalid = 0
    for c in df.columns:
        if _numeric_text(df[c]):
            invalid += 1
            issues.append(
                {
                    "check": "numbers_as_text",
                    "column": str(c),
                    "count": int(df[c].notna().sum()),
                    "severity": "red",
                    "problem": f"{c} contains numbers stored as text.",
                    "fix": {
                        "node": "prep.convert_types",
                        "label": "Convert to numbers",
                        "params": {
                            "columns": [str(c)],
                            "to": "number",
                            "decimal_comma": bool(df[c].astype(str).str.contains(",").any()),
                        },
                    },
                }
            )
        elif _date_text(df[c]):
            invalid += 1
            issues.append(
                {
                    "check": "dates_as_text",
                    "column": str(c),
                    "count": int(df[c].notna().sum()),
                    "severity": "amber",
                    "problem": f"{c} contains dates stored as text.",
                    "fix": {"node": "prep.dates", "label": "Read as dates", "params": {"column": str(c)}},
                }
            )
    validity = 1 - invalid / n_cols if n_cols else 1.0
    text_cols = [
        c
        for c in df.columns
        if not ptypes.is_numeric_dtype(df[c]) and not ptypes.is_datetime64_any_dtype(df[c])
    ]
    inconsistent = 0
    for c in text_cols:
        v = _variants(df[c])
        if v:
            inconsistent += 1
            examples = "; ".join(" / ".join(f"'{x}'" for x in g[:3]) for g in v[:2])
            issues.append(
                {
                    "check": "inconsistent_labels",
                    "column": str(c),
                    "count": len(v),
                    "severity": "amber",
                    "problem": f"{c} has labels that differ only by spaces or capitals: {examples}.",
                    "fix": {
                        "node": "prep.clean_text",
                        "label": "Clean text",
                        "params": {"columns": [str(c)], "case": "title"},
                    },
                }
            )
    consistency = 1 - inconsistent / len(text_cols) if text_cols else 1.0
    for c in text_cols:  # advice only: not part of the score
        order = _ordinal_order(df[c])
        if order:
            issues.append(
                {
                    "check": "ordered_scale",
                    "column": str(c),
                    "count": 0,
                    "severity": "amber",
                    "problem": f"{c} looks like an ordered scale ({' < '.join(order)}) but is treated as "
                    "unordered categories.",
                    "fix": {
                        "node": "prep.convert_types",
                        "label": "Make it an ordered scale",
                        "params": {"columns": [str(c)], "to": "ordered", "order": ", ".join(order)},
                    },
                }
            )
    extreme_total, numeric_cells = 0, 0
    for c in df.columns:
        s = df[c]
        if not ptypes.is_numeric_dtype(s) or ptypes.is_bool_dtype(s):
            continue
        x = s.dropna().astype(float)
        numeric_cells += len(x)
        if len(x) < 8:
            continue
        q1, q3 = np.quantile(x, [0.25, 0.75])
        iqr = q3 - q1
        if iqr <= 0:
            continue
        n_ext = int(((x < q1 - 3 * iqr) | (x > q3 + 3 * iqr)).sum())
        if n_ext:
            extreme_total += n_ext
            issues.append(
                {
                    "check": "extreme_values",
                    "column": str(c),
                    "count": n_ext,
                    "severity": "amber",
                    "problem": f"{n_ext} extreme value(s) in {c} (beyond 3 × IQR; "
                    f"min {x.min():g}, max {x.max():g}).",
                    "fix": {
                        "node": "prep.outliers",
                        "label": "Flag outliers",
                        "params": {"columns": [str(c)], "method": "iqr", "k": 3, "action": "flag"},
                    },
                }
            )
    plausibility = 1 - min(1.0, 10 * extreme_total / numeric_cells) if numeric_cells else 1.0
    useless = []
    for c in df.columns:
        if df[c].notna().sum() == 0:
            useless.append((str(c), "is empty"))
        elif df[c].nunique(dropna=True) == 1 and n_rows > 1:
            useless.append((str(c), f"has the same value everywhere ({df[c].dropna().iloc[0]})"))
    for c, why in useless:
        issues.append(
            {
                "check": "useless_column",
                "column": c,
                "count": 1,
                "severity": "amber",
                "problem": f"{c} {why}.",
                "fix": {"node": "prep.select_columns", "label": "Remove the column", "params": {"drop": [c]}},
            }
        )
    structure = 1 - len(useless) / n_cols if n_cols else 1.0
    comps = {
        "completeness": completeness,
        "uniqueness": uniqueness,
        "validity": validity,
        "consistency": consistency,
        "plausibility": plausibility,
        "structure": structure,
    }
    issues.sort(key=lambda i: (SEVERITY_ORDER[i["severity"]], -i["count"]))
    return comps, issues


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    comps, issues = assess(df)
    score = math.floor(sum(WEIGHTS[k] * v for k, v in comps.items()) + 1e-9)  # problems never round up to 100
    grade = "excellent" if score >= 90 else "good" if score >= 75 else "needs work" if score >= 50 else "poor"
    shown = [i for i in issues if i["severity"] != "green"]
    values = {"score": score, **comps, "n_issues": len(shown)}
    checks = [
        Check(
            i["check"],
            f"{CHECK_TITLES[i['check']]}: {i['column']}" if i["column"] else CHECK_TITLES[i["check"]],
            i["severity"],
            i["problem"],
            i["fix"]["label"],
        )
        for i in shown[:30]
    ]
    alternatives = [{**i["fix"], "reason": i["problem"]} for i in shown[:12]]
    table = pd.DataFrame(
        [{k: i[k] for k in ("severity", "check", "column", "count", "problem")} for i in issues],
        columns=["severity", "check", "column", "count", "problem"],
    )
    report = ctx.report(
        title="Data quality",
        method="Data Quality Score",
        values=values,
        template_values={
            "grade": grade,
            "top": (shown[0]["problem"][0].lower() + shown[0]["problem"][1:]).rstrip(".") if shown else "",
        },
        tables=[
            Table(
                "Score components",
                [("component", "Component", "text"), ("value", "Score", "pct"), ("weight", "Weight", "int")],
                [{"component": k, "value": v, "weight": WEIGHTS[k]} for k, v in comps.items()],
            ),
            Table(
                "Issues",
                [("severity", "", "text"), ("column", "Variable", "text"), ("problem", "Problem", "text")],
                [{k: i[k] for k in ("severity", "column", "problem")} for i in issues],
            ),
        ],
        checks=checks,
        alternatives=alternatives,
    )
    ctx.extra["score"] = score
    return {"report": report, "table": table}
