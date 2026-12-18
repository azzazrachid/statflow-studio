"""Safe expression language (ADR 0011): results and refusals."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from statflow_core.data.expressions import evaluate_mask, evaluate_series
from statflow_core.nodes.types import NodeError

DF = pd.DataFrame(
    {
        "age": [19, 24, 31, np.nan],
        "track": ["science", "arts", "science", "arts"],
        "q1": [1, 2, 3, 4],
        "q2": [3, np.nan, 5, 4],
        "study hours": [5.0, 10.0, 0.0, 2.5],
        "العمر": [1, 2, 3, 4],
        "when": ["2026-01-15", "2026-03-01", "bad", None],
    }
)


def test_arithmetic_and_rowwise():
    assert evaluate_series(DF, "(q1 + q2) / 2").tolist()[0] == 2
    assert np.isnan(evaluate_series(DF, "(q1 + q2) / 2").iloc[1])  # missing propagates
    assert evaluate_series(DF, "row_mean(q1, q2)").tolist() == [2, 2, 4, 4]  # row_mean skips missing
    assert evaluate_series(DF, "`study hours` * 60").tolist() == [300, 600, 0, 150]
    assert evaluate_series(DF, "العمر + 1").tolist() == [2, 3, 4, 5]
    assert np.isnan(evaluate_series(DF, "q1 / (q1 - q1)").iloc[0])  # division by zero -> missing


def test_conditions_with_spreadsheet_habits():
    assert evaluate_mask(DF, 'age >= 20 and track == "science"').tolist() == [False, False, True, False]
    assert evaluate_mask(DF, 'track = "arts" OR age < 20').tolist() == [True, True, False, True]
    assert evaluate_mask(DF, 'track <> "arts"').tolist() == [True, False, True, False]
    assert evaluate_mask(DF, 'track in ["arts"]').tolist() == [False, True, False, True]
    assert evaluate_mask(DF, "is_missing(age)").tolist() == [False, False, False, True]
    assert evaluate_mask(DF, "18 < age < 30").tolist() == [True, True, False, False]
    assert evaluate_mask(DF, 'contains(track, "=")').tolist() == [False] * 4  # '=' inside quotes untouched


def test_functions():
    assert evaluate_series(DF, 'if_else(age < 25, "young", "older")').tolist()[:3] == [
        "young",
        "young",
        "older",
    ]
    assert evaluate_series(DF, "round(zscore(q1), 3)").tolist() == [-1.162, -0.387, 0.387, 1.162]
    assert evaluate_series(DF, "year(when)").tolist()[:2] == [2026, 2026]
    assert evaluate_series(DF, "q1 - mean(q1)").tolist() == [-1.5, -0.5, 0.5, 1.5]
    assert evaluate_series(DF, 'concat(track, "-", q1)').tolist()[0] == "science-1"


@pytest.mark.parametrize(
    "expr",
    [
        "__import__('os').system('echo hi')",
        "age.__class__",
        "open('x')",
        "[c for c in age]",
        "lambda: 1",
        "eval('1')",
        "age; age",
    ],
)
def test_refuses_anything_outside_the_whitelist(expr):
    with pytest.raises(NodeError) as e:
        evaluate_series(DF, expr)
    assert e.value.code == "invalid_expression"


def test_helpful_errors():
    with pytest.raises(NodeError) as e:
        evaluate_series(DF, "agee + 1")
    assert "'age'" in e.value.why
    with pytest.raises(NodeError) as e:
        evaluate_mask(DF, "age + 1")
    assert "yes/no" in e.value.message
    with pytest.raises(NodeError) as e:
        evaluate_series(DF, "sqroot(age)")
    assert "sqrt" in e.value.why


def test_dates_mix_columns_and_single_values():
    df = pd.DataFrame({"d": ["2024-01-05", "2024-03-01", None]})
    out = evaluate_series(df, "days_between(d, '2024-03-05')")
    assert out.tolist()[:2] == [60, 4]
    assert pd.isna(out.iloc[2])
    assert evaluate_series(df, "days_between(d, today())").notna().sum() == 2
    assert int(evaluate_series(df, "year(today())").iloc[0]) >= 2026
    assert evaluate_series(df, "weekday(d)").tolist()[:2] == [5, 5]  # Friday = 5 (Monday = 1)
