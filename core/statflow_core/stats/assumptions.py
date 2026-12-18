"""Assumption checks shown as traffic lights (green = fine, amber = be careful, red = use the alternative).

Rules (documented in docs/explanation/assumptions.md):
- Normality: Shapiro–Wilk per group (3 ≤ n ≤ 5000). Violated with every group n ≥ 30 → amber (the
  t-test/ANOVA is robust by the central limit theorem); violated with a small group → red.
- Equal variances: Brown–Forsythe test (Levene with medians). Red only when the method needs it.
- Expected counts (chi-square): Cochran's rule — no expected count < 1 and at most 20 % below 5.
- Extreme values: points beyond 3 × IQR from the quartiles.
"""

from __future__ import annotations

import numpy as np
from scipy import stats

from statflow_core.stats.apa import p_text
from statflow_core.stats.report import Check

LARGE_GROUP = 30


def normality(groups: dict[str, np.ndarray], alternative: str = "", what: str = "values") -> Check:
    rows = []
    worst = "green"
    for name, x in groups.items():
        x = np.asarray(x, dtype=float)
        n = len(x)
        if n < 3 or np.ptp(x) == 0:
            rows.append(f"{name}: not testable (n = {n})")
            worst = "grey" if worst == "green" else worst
            continue
        sample = x if n <= 5000 else np.random.default_rng(2027).choice(x, 5000, replace=False)
        w, p = stats.shapiro(sample)
        rows.append(f"{name}: W = {w:.3f}, {p_text(p)}")
        if p < 0.05:
            level = "amber" if n >= LARGE_GROUP else "red"
            if level == "red" or worst != "red":
                worst = level
    single = len(groups) == 1
    label = "Normality" + ("" if single else " in each group")
    if worst == "green":
        detail = f"The {what} look roughly normal (Shapiro–Wilk). " + "; ".join(rows)
        fix = ""
    elif worst == "amber":
        detail = (
            f"The {what} are not perfectly normal, but the groups are large (n ≥ {LARGE_GROUP}), so the "
            "result stays reliable. " + "; ".join(rows)
        )
        fix = ""
    elif worst == "red":
        detail = f"The {what} are clearly not normal and a group is small. " + "; ".join(rows)
        fix = f"Use {alternative} instead." if alternative else ""
    else:
        detail = "Too few values to test normality. " + "; ".join(rows)
        fix = ""
    return Check("normality", label, worst, detail, fix)  # type: ignore[arg-type]


def equal_variances(groups: dict[str, np.ndarray], required: bool, alternative: str = "") -> Check:
    arrays = [np.asarray(x, dtype=float) for x in groups.values() if len(x) >= 2]
    if len(arrays) < 2:
        return Check("equal_variances", "Equal spread", "grey", "Not testable.")
    _stat, p = stats.levene(*arrays, center="median")
    sds = ", ".join(f"{k}: SD {np.std(v, ddof=1):.2f}" for k, v in groups.items() if len(v) >= 2)
    if p >= 0.05:
        return Check(
            "equal_variances",
            "Equal spread",
            "green",
            f"The groups have a similar spread (Brown–Forsythe, {p_text(p)}). {sds}.",
        )
    if not required:
        return Check(
            "equal_variances",
            "Equal spread",
            "green",
            f"The spread differs between groups (Brown–Forsythe, {p_text(p)}), which this method already "
            f"allows for. {sds}.",
        )
    return Check(
        "equal_variances",
        "Equal spread",
        "red",
        f"The spread differs between groups (Brown–Forsythe, {p_text(p)}). {sds}.",
        f"Use {alternative} instead." if alternative else "",
    )


def expected_counts(expected: np.ndarray) -> Check:
    e = np.asarray(expected, dtype=float).ravel()
    below5 = float(np.mean(e < 5)) if e.size else 0.0
    minimum = float(e.min()) if e.size else 0.0
    detail = f"Smallest expected count {minimum:.2f}; {below5 * 100:.0f}% of cells below 5."
    if minimum >= 5:
        return Check("expected_counts", "Enough data per cell", "green", detail)
    if minimum >= 1 and below5 <= 0.2:
        return Check(
            "expected_counts", "Enough data per cell", "amber", detail + " Acceptable (Cochran's rule)."
        )
    return Check(
        "expected_counts",
        "Enough data per cell",
        "red",
        detail + " Too many small cells for the chi-square approximation.",
        "Use Fisher's exact test (2 × 2 tables), or merge small categories with Recode.",
    )


def extreme_values(groups: dict[str, np.ndarray]) -> Check:
    found = []
    for name, x in groups.items():
        x = np.asarray(x, dtype=float)
        if len(x) < 4:
            continue
        q1, q3 = np.quantile(x, [0.25, 0.75])
        iqr = q3 - q1
        n_ext = int(np.sum((x < q1 - 3 * iqr) | (x > q3 + 3 * iqr))) if iqr > 0 else 0
        if n_ext:
            found.append(f"{name}: {n_ext}")
    if not found:
        return Check("extreme_values", "No extreme values", "green", "No value lies beyond 3 × IQR.")
    return Check(
        "extreme_values",
        "Extreme values",
        "amber",
        "Some values lie far from the rest (beyond 3 × IQR) — " + ", ".join(found) + ". Check they are not "
        "data-entry errors.",
        "Look at a Box plot; use the Outliers node if they are errors.",
    )
