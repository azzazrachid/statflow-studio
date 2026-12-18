"""Preparation nodes: hand-checked results, metadata carried forward, friendly errors."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from statflow_core.data.meta import get_meta, measure_of, set_meta
from statflow_core.nodes.types import NodeError

from ..conftest import run_node


def people() -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 5, 5],
            "age": [19, 24, 31, 45, -99, -99],
            "sex": ["F", "m ", "M", "f", "F", "F"],
            "q1": [1, 2, 3, 4, 5, 5],
            "q2": [5, 4, np.nan, 2, 1, 1],
            "joined": ["15/01/2026", "01/03/2026", "31/12/2025", "bad", None, None],
        }
    )
    return set_meta(df, labels={"age": "Age in years"})


def table(node: str, params: dict, df: pd.DataFrame | None = None) -> tuple[pd.DataFrame, object]:
    out, ctx = run_node(node, {"table": people() if df is None else df}, params)
    return out["table"], ctx


def test_filter_keeps_metadata():
    t, ctx = table("prep.filter", {"condition": "age >= 20"})
    assert t["id"].tolist() == [2, 3, 4]
    assert get_meta(t)["labels"]["age"] == "Age in years"
    assert "Kept 3 of 6" in ctx.extra["interpretation"]
    t, _ = table("prep.filter", {"condition": "age >= 20", "invert": True})
    assert len(t) == 3


def test_select_and_rename():
    t, _ = table("prep.select_columns", {"keep": ["age", "id"], "rename": "age = âge"})
    assert list(t.columns) == ["âge", "id"]
    assert get_meta(t)["labels"] == {"âge": "Age in years"}
    with pytest.raises(NodeError):
        table("prep.select_columns", {"keep": ["id", "age"], "rename": "age = id"})


def test_recode_ranges_else_and_reverse():
    t, _ = table(
        "prep.recode",
        {
            "column": "age",
            "rules": "lowest : 0 = missing\n18 : 24 = young\nelse = older",
            "new_name": "age_group",
            "ordered": True,
        },
    )
    assert t["age_group"].tolist()[:4] == ["young", "young", "older", "older"]
    assert t["age_group"].isna().sum() == 2
    assert (
        list(t["age_group"].cat.categories) == ["young", "older"] and measure_of(t, "age_group") == "ordinal"
    )
    t, _ = table("prep.recode", {"column": "q1", "rules": "1=5; 2=4; 4=2; 5=1"})
    assert t["q1"].tolist() == [5, 4, 3, 2, 1, 1]  # 3 kept unchanged, numbers stay numbers
    assert pd.api.types.is_numeric_dtype(t["q1"])


def test_compute_scale_score():
    t, _ctx = table(
        "prep.compute", {"name": "score", "formula": "row_mean(q1, q2)", "label": "Mean of items"}
    )
    assert t["score"].tolist() == [3, 3, 3, 3, 3, 3]
    assert get_meta(t)["labels"]["score"] == "Mean of items"


def test_missing_codes_then_drop_or_fill():
    t, ctx = table("prep.missing_values", {"columns": ["age"], "codes": "-99", "strategy": "keep"})
    assert t["age"].isna().sum() == 2 and "2 coded" in ctx.extra["interpretation"]
    t, _ = table("prep.missing_values", {"columns": ["age"], "codes": "-99", "strategy": "drop_rows"})
    assert len(t) == 4
    t, ctx = table("prep.missing_values", {"columns": ["q2"], "strategy": "median"})
    assert t["q2"].iloc[2] == 2 and ctx.warnings
    t, _ = table("prep.missing_values", {"columns": ["q2"], "strategy": "flag"})
    assert t["q2_missing"].tolist() == [0, 0, 1, 0, 0, 0]


def test_outliers_iqr_flag_and_winsorize():
    df = pd.DataFrame({"x": [10, 11, 12, 13, 14, 100.0]})
    t, _ = table("prep.outliers", {"columns": ["x"], "action": "flag"}, df)
    assert t["x_outlier"].tolist() == [0, 0, 0, 0, 0, 1]
    q1, q3 = np.quantile(df["x"], [0.25, 0.75])
    t, _ = table("prep.outliers", {"columns": ["x"], "action": "winsorize"}, df)
    assert t["x"].iloc[-1] == pytest.approx(q3 + 1.5 * (q3 - q1))


def test_dates_day_first_and_parts():
    t, ctx = table("prep.dates", {"column": "joined", "weekday": True})
    assert t["joined_month"].tolist()[:3] == [1, 3, 12]
    assert t["joined_year"].tolist()[2] == 2025
    assert any("could not be read" in w for w in ctx.warnings)


def test_duplicates_clean_text_convert_sort():
    t, _ = table("prep.remove_duplicates", {})
    assert len(t) == 5
    t, _ = table("prep.clean_text", {"columns": ["sex"], "case": "upper"})
    assert sorted(t["sex"].unique()) == ["F", "M"]
    t, _ = table("prep.convert_types", {"columns": ["q1"], "to": "ordered", "order": "1, 2, 3, 4, 5"})
    assert t["q1"].cat.ordered and measure_of(t, "q1") == "ordinal"
    df = pd.DataFrame({"v": ["12,5", "1.234,5", "x"]})
    t, ctx = table("prep.convert_types", {"columns": ["v"], "to": "number", "decimal_comma": True}, df)
    assert t["v"].tolist()[:2] == [12.5, 1234.5] and ctx.warnings
    t, _ = table("prep.sort", {"by": ["age"], "descending": True})
    assert t["age"].tolist()[0] == 45


def test_join_left_with_warnings():
    left = pd.DataFrame({"id": [1, 2, 3], "x": [1, 2, 3]})
    right = pd.DataFrame({"id": ["1", "2", "2"], "y": ["a", "b", "c"]})
    out, ctx = run_node("prep.join", {"left": left, "right": right}, {})
    t = out["table"]
    assert len(t) == 4 and t["y"].isna().sum() == 1
    assert len(ctx.warnings) == 2  # duplicated key + unmatched row


def test_pivot_round_trip():
    long = pd.DataFrame({"s": [1, 1, 2, 2], "time": ["t2", "t1", "t1", "t2"], "y": [5.0, 3.0, 4.0, 6.0]})
    wide, _ = table("prep.pivot_wider", {"id_columns": ["s"], "names_from": "time", "values_from": "y"}, long)
    assert list(wide.columns) == ["s", "t1", "t2"] and wide["t2"].tolist() == [5.0, 6.0]
    back, _ = table(
        "prep.pivot_longer", {"columns": ["t1", "t2"], "names_to": "time", "values_to": "y"}, wide
    )
    assert back["y"].tolist() == [3.0, 5.0, 4.0, 6.0]
