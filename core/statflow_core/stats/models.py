"""Regression models: design matrix with treatment coding, OLS and logistic regression.

Categorical predictors use treatment (dummy) coding with the first level as reference, named
``variable[level]`` — the same model as R's default ``contr.treatment``.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from pandas.api import types as ptypes

from statflow_core.nodes.types import NodeError
from statflow_core.stats.columns import level_order, numeric


@dataclass
class Design:
    X: np.ndarray
    terms: list[str]  # column names, "(Intercept)" first
    source: list[str]  # predictor each term comes from ("" for the intercept)
    reference: dict[str, str] = field(default_factory=dict)  # categorical predictor -> reference level


def is_categorical(df: pd.DataFrame, column: str, forced: list[str]) -> bool:
    s = df[column]
    return column in forced or not (ptypes.is_numeric_dtype(s) and not ptypes.is_bool_dtype(s))


def design_matrix(df: pd.DataFrame, predictors: list[str], categorical: list[str]) -> Design:
    cols: list[np.ndarray] = [np.ones(len(df))]
    terms = ["(Intercept)"]
    source = [""]
    reference: dict[str, str] = {}
    for p in predictors:
        if is_categorical(df, p, categorical):
            levels = level_order(df[p])
            if len(levels) < 2:
                raise NodeError(
                    f"'{p}' has only one value, so it cannot explain anything.",
                    why="A predictor must vary.",
                    fix=f"Remove '{p}' from the predictors.",
                    code="constant_predictor",
                )
            if len(levels) > 30:
                raise NodeError(
                    f"'{p}' has {len(levels)} categories — too many for a predictor.",
                    why="Each category becomes its own coefficient.",
                    fix="Group categories with Recode, or treat the variable as a number with Convert types.",
                    code="too_many_levels",
                )
            reference[p] = str(levels[0])
            for lv in levels[1:]:
                cols.append((df[p] == lv).to_numpy(dtype=float))
                terms.append(f"{p}[{lv}]")
                source.append(p)
        else:
            cols.append(numeric(df, p, "predictor").to_numpy(dtype=float))
            terms.append(p)
            source.append(p)
    return Design(np.column_stack(cols), terms, source, reference)


def vif(X: np.ndarray) -> list[float | None]:
    """Variance inflation factor of each non-intercept column: 1 / (1 − R²ⱼ)."""
    out: list[float | None] = [None]
    for j in range(1, X.shape[1]):
        if X.shape[1] <= 2:
            out.append(1.0)
            continue
        others = np.delete(X, j, axis=1)
        beta, *_ = np.linalg.lstsq(others, X[:, j], rcond=None)
        resid = X[:, j] - others @ beta
        tss = float(np.sum((X[:, j] - X[:, j].mean()) ** 2))
        r2 = 1 - float(np.sum(resid**2)) / tss if tss > 0 else 1.0
        out.append(math.inf if r2 >= 1 else 1 / (1 - r2))
    return out


def check_rank(X: np.ndarray, terms: list[str], n: int) -> None:
    if n <= X.shape[1]:
        raise NodeError(
            f"Too few rows ({n}) for {X.shape[1]} coefficients.",
            why="A model needs more observations than coefficients.",
            fix="Use fewer predictors, or check missing values.",
            code="too_few_rows",
        )
    if np.linalg.matrix_rank(X) < X.shape[1]:
        raise NodeError(
            "Some predictors are exact copies or combinations of others.",
            why="The model cannot separate their effects (perfect multicollinearity).",
            fix="Remove one of the overlapping predictors: " + ", ".join(terms[1:]),
            code="singular_design",
        )


def fit_ols(y: np.ndarray, d: Design) -> dict[str, Any]:
    import statsmodels.api as sm

    check_rank(d.X, d.terms, len(y))
    res = sm.OLS(y, d.X).fit()
    infl = res.get_influence()
    n, k = d.X.shape
    rss = float(np.sum(res.resid**2))
    aic = n * math.log(rss / n) + n * math.log(2 * math.pi) + n + 2 * (k + 1)  # R's AIC (sigma counted)
    return {"res": res, "cooks": np.asarray(infl.cooks_distance[0]), "aic": aic, "n": n, "k": k}


def fit_logit(y: np.ndarray, d: Design) -> Any:
    import statsmodels.api as sm
    from statsmodels.tools.sm_exceptions import PerfectSeparationError, PerfectSeparationWarning

    check_rank(d.X, d.terms, len(y))
    with warnings.catch_warnings():
        warnings.simplefilter("error", PerfectSeparationWarning)
        try:
            return sm.GLM(y, d.X, family=sm.families.Binomial()).fit(tol=1e-12, maxiter=100)
        except (PerfectSeparationError, PerfectSeparationWarning) as exc:
            raise NodeError(
                "A predictor separates the two outcomes perfectly.",
                why="When one value always means 'yes' and another always 'no', the coefficients grow "
                "without limit and cannot be estimated.",
                fix="Remove that predictor or merge categories; with very small samples, collect more data.",
                code="perfect_separation",
            ) from exc
