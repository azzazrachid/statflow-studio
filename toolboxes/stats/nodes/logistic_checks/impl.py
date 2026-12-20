"""stats.logistic_checks — is a logistic regression appropriate for these data?

Eight checks with traffic lights, each computed (nothing is assumed): outcome balance, events per
predictor, separation, multicollinearity (VIF), missing predictor values, linearity of the logit
(Box-Tidwell), influential observations (Cook's distance) and independence (a design question, checked
only when a cluster column is given).
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd

from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.stats.apa import num, p_text
from statflow_core.stats.columns import level_order, require
from statflow_core.stats.models import design_matrix, is_categorical, vif
from statflow_core.stats.report import Check, Table

R_EPS = 10 * np.finfo(float).eps  # glm.fit's "fitted probabilities numerically 0 or 1" threshold


def _fit(y: np.ndarray, X: np.ndarray) -> Any:
    import statsmodels.api as sm
    from statsmodels.tools.sm_exceptions import PerfectSeparationError, PerfectSeparationWarning

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # exp overflow while separated data diverge
        warnings.simplefilter("error", PerfectSeparationWarning)
        try:
            return sm.GLM(y, X, family=sm.families.Binomial()).fit(tol=1e-12, maxiter=100)
        except (PerfectSeparationError, PerfectSeparationWarning):
            return None


def _separates(x: pd.Series, y: np.ndarray, categorical: bool) -> bool:
    """True when this predictor alone predicts the outcome perfectly (complete separation)."""
    if categorical:
        # quasi-complete: a category where every row has the same outcome
        return any(len(set(y[(x == lv).to_numpy()])) == 1 for lv in x.unique())
    v = x.to_numpy(float)
    return bool(v[y == 1].min() > v[y == 0].max() or v[y == 0].min() > v[y == 1].max())


def run(inputs: dict[str, Any], params: dict[str, Any], ctx: NodeContext) -> dict[str, Any]:
    df = inputs["table"]
    outcome = require(df, params["outcome"], "outcome")
    predictors = [p for p in params["predictors"] if p != outcome]
    if not predictors:
        raise NodeError(
            "Choose at least one predictor.",
            why="The checks look at the predictors of the planned model.",
            fix="Pick the same predictors as in the logistic regression.",
            code="missing_parameter",
        )
    for p in predictors:
        require(df, p, "predictor")
    cluster = params.get("cluster") or ""
    if cluster:
        require(df, cluster, "cluster")
    forced = list(params["categorical"])
    used = [outcome, *predictors, *([cluster] if cluster else [])]
    n_all = len(df)
    data = df.dropna(subset=used)
    n = len(data)
    levels = [str(v) for v in level_order(data[outcome])]
    if len(levels) != 2:
        raise NodeError(
            f"'{outcome}' has {len(levels)} different values; logistic regression needs exactly two.",
            why=f"Values: {', '.join(levels[:8])}.",
            fix="Use Recode to make a yes/no variable, or choose another outcome.",
            code="not_binary",
        )
    event = params["event"] or levels[1]
    if event not in levels:
        raise NodeError(
            f"'{event}' is not a value of '{outcome}'.",
            why=f"Values: {', '.join(levels)}.",
            fix="Choose the event value again.",
            code="unknown_group",
        )
    y = (data[outcome].astype(str) == event).to_numpy(float)
    d = design_matrix(data, predictors, forced)
    n_event = int(y.sum())
    minority = min(n_event, n - n_event)
    k = len(d.terms) - 1
    epv = minority / max(k, 1)
    values: dict[str, Any] = {"n": n, "n_event": n_event, "epv": epv, "n_rows": n_all}
    checks: list[Check] = []

    # 1 outcome balance
    share = minority / n if n else 0.0
    values["minority_share"] = share
    checks.append(
        Check(
            "outcome",
            "Outcome with two values, not too rare",
            "green" if share >= 0.1 else "amber",
            f"{n_event} of {n} rows are '{event}' ({num(n_event / n * 100, 1)}%).",
            ""
            if share >= 0.1
            else "A rare outcome needs more data; consider penalised logistic regression (Predict mode).",
        )
    )
    # 2 events per predictor
    status = "green" if epv >= 10 else "amber" if epv >= 5 else "red"
    checks.append(
        Check(
            "events_per_variable",
            "Enough events per predictor",
            status,
            f"{num(epv, 1)} cases of the rarer outcome per coefficient ({minority} / {k}); 10 or more "
            f"is a common guideline.",
            ""
            if status == "green"
            else "Use fewer predictors, collect more data, or use a penalty (Predict mode).",
        )
    )
    # 3 separation
    separating = [p for p in predictors if _separates(data[p], y, is_categorical(data, p, forced))]
    res = _fit(y, d.X)
    extreme = 0
    if res is not None:
        prob = np.asarray(res.fittedvalues)
        extreme = int(np.sum((prob < R_EPS) | (prob > 1 - R_EPS)))
    values["separation"] = bool(separating or res is None)
    values["fitted_extreme"] = extreme
    if separating or res is None:
        checks.append(
            Check(
                "separation",
                "No separation",
                "red",
                ("Perfect separation by: " + ", ".join(separating) + ".")
                if separating
                else "The model cannot be estimated: a combination of predictors separates the outcomes.",
                "Use penalised logistic regression (Predict mode with a penalty), merge categories, or "
                "remove the predictor.",
            )
        )
    else:
        checks.append(
            Check(
                "separation",
                "No separation",
                "amber" if extreme else "green",
                f"{extreme} fitted probabilities are numerically 0 or 1."
                if extreme
                else "No predictor separates the outcomes; no fitted probability is numerically 0 or 1.",
                "Some coefficients may be unstable; consider a penalty." if extreme else "",
            )
        )
    # 4 multicollinearity
    rows: list[dict[str, Any]] = []
    vifs = vif(d.X)
    for j, term in enumerate(d.terms[1:], 1):
        values[f"vif.{term}"] = vifs[j]
        rows.append({"term": term, "vif": vifs[j]})
    if k > 1:
        worst = max(v for v in vifs[1:] if v is not None)
        status = "green" if worst < 5 else "amber" if worst < 10 else "red"
        checks.append(
            Check(
                "multicollinearity",
                "Predictors not too similar",
                status,
                f"Largest VIF = {num(worst)} ({d.terms[vifs.index(worst)]}).",
                "" if status == "green" else "Remove or combine overlapping predictors.",
            )
        )
    else:
        checks.append(
            Check("multicollinearity", "Predictors not too similar", "grey", "Only one coefficient.")
        )
    # 5 missing values of the predictors
    missing = {p: float(df[p].isna().mean()) for p in predictors}
    for p, share_missing in missing.items():
        values[f"missing.{p}"] = share_missing
    dropped = (n_all - n) / n_all if n_all else 0.0
    values["dropped_share"] = dropped
    status = "green" if dropped <= 0.05 else "amber" if dropped <= 0.2 else "red"
    worst_p = max(missing, key=lambda p: missing[p])
    checks.append(
        Check(
            "missing",
            "Few missing values",
            status,
            f"{n_all - n} of {n_all} rows ({num(dropped * 100, 1)}%) are left out because a value is missing"
            + (
                f"; most missing: {worst_p} ({num(missing[worst_p] * 100, 1)}%)." if missing[worst_p] else "."
            ),
            ""
            if status == "green"
            else "Check why values are missing; consider Handle missing values before the model.",
        )
    )
    # 6 linearity of the logit (Box-Tidwell: x·ln(x) terms added together)
    numeric = [p for p in predictors if not is_categorical(data, p, forced)]
    testable = [p for p in numeric if bool((data[p] > 0).all())]
    skipped = [p for p in numeric if p not in testable]
    if testable and res is not None:
        extra = np.column_stack([data[p].to_numpy(float) * np.log(data[p].to_numpy(float)) for p in testable])
        bt = _fit(y, np.column_stack([d.X, extra]))
        if bt is not None:
            pvals = np.asarray(bt.pvalues)[-len(testable) :]
            for p, pv in zip(testable, pvals, strict=True):
                values[f"box_tidwell.{p}.p"] = float(pv)
            bad = [p for p, pv in zip(testable, pvals, strict=True) if pv < 0.05]
            detail = "; ".join(f"{p}: {p_text(float(pv))}" for p, pv in zip(testable, pvals, strict=True))
            if skipped:
                detail += f". Not tested (values ≤ 0): {', '.join(skipped)}"
            checks.append(
                Check(
                    "linearity",
                    "Straight-line effect on the log-odds",
                    "amber" if bad else "green",
                    f"Box-Tidwell test — {detail}.",
                    ("Consider a transformation or splines for: " + ", ".join(bad) + ".") if bad else "",
                )
            )
        else:
            checks.append(
                Check(
                    "linearity",
                    "Straight-line effect on the log-odds",
                    "grey",
                    "The test model could not be estimated.",
                )
            )
    else:
        why = (
            "No numeric predictor with only positive values."
            if not testable
            else "The model could not be estimated."
        )
        checks.append(Check("linearity", "Straight-line effect on the log-odds", "grey", why))
    for row in rows:
        row["box_tidwell_p"] = values.get(f"box_tidwell.{row['term']}.p")
        row["missing"] = missing.get(row["term"])
    # 7 influential observations
    if res is not None:
        cooks = np.asarray(res.get_influence().cooks_distance[0])
        cmax = float(np.max(cooks))
        over = int(np.sum(cooks > 4 / n))
        values.update({"cooks_max": cmax, "cooks_over": over})
        checks.append(
            Check(
                "influence",
                "No single case drives the result",
                "amber" if cmax >= 1 else "green",
                f"Largest Cook's distance = {num(cmax)}; {over} cases above 4/n = {num(4 / n, 3)}.",
                "Look at the rows with the largest Cook's distance and refit without them as a "
                "sensitivity check."
                if cmax >= 1
                else "",
            )
        )
    else:
        checks.append(
            Check(
                "influence", "No single case drives the result", "grey", "The model could not be estimated."
            )
        )
    # 8 independence (design)
    if cluster:
        groups = int(data[cluster].nunique())
        values["clusters"] = groups
        repeated = groups < n
        checks.append(
            Check(
                "independence",
                "Independent observations",
                "amber" if repeated else "green",
                f"{groups} values of '{cluster}' for {n} rows"
                + (": some rows belong to the same unit." if repeated else ": one row per unit."),
                "Rows from the same unit are related: a mixed-effects or GEE logistic model fits this design."
                if repeated
                else "",
            )
        )
    else:
        checks.append(
            Check(
                "independence",
                "Independent observations",
                "grey",
                "Cannot be checked from the data: does each row come from a different person or unit?",
                "If several rows come from the same person, class or site, choose that column as "
                "'Cluster' here.",
            )
        )
    counts = {s: sum(c.status == s for c in checks) for s in ("green", "amber", "red", "grey")}
    values.update({f"n_{s}": v for s, v in counts.items()})
    report = ctx.report(
        title=f"Checks for {outcome} = {event} ~ {' + '.join(predictors)}",
        method="Logistic regression checks",
        values=values,
        template_values={"outcome": outcome, "event": event, "n_checks": len(checks)},
        tables=[
            Table(
                "Predictors",
                [
                    ("term", "Term", "text"),
                    ("vif", "VIF", "num2"),
                    ("box_tidwell_p", "Box-Tidwell p", "p"),
                    ("missing", "Missing", "pct"),
                ],
                rows,
                note=(
                    "VIF of the predictor columns; Box-Tidwell x·ln(x) terms added together; missing: "
                    "share of all input rows."
                ),
            )
        ],
        checks=checks,
    )
    return {"report": report, "table": pd.DataFrame(rows)}
