"""Unit tests for the Phase 0 nodes, with hand-checked values."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from statflow_core.nodes.types import NodeContext, NodeError

from ..conftest import STUDENTS


def _run(registry, node_id: str, inputs: dict, params: dict | None = None):
    m = registry.get(node_id)
    ctx = NodeContext(node_id="t", manifest_dir=m.directory, data_dir=Path("."), manifest=m.data)
    out = m.run_function()(inputs, m.resolve_params(params or {}), ctx)
    return out, ctx


# ---------- io.read_csv ----------


def test_read_students(registry):
    out, ctx = _run(registry, "io.read_csv", {}, {"path": str(STUDENTS)})
    df = out["table"]
    assert df.shape == (300, 12)
    assert df["final_grade"].isna().sum() == 6
    assert ctx.extra["detected"]["delimiter"] == ","


def test_read_semicolon_decimal_comma(registry, tmp_path):
    f = tmp_path / "fr.csv"
    f.write_text("nom;note\nA;12,5\nB;14,25\n", encoding="utf-8")
    out, _ = _run(registry, "io.read_csv", {}, {"path": str(f), "decimal": ","})
    assert out["table"]["note"].tolist() == [12.5, 14.25]


def test_read_arabic_cp1256_in_non_ascii_path(registry, tmp_path):
    d = tmp_path / "مجلد بيانات é"
    d.mkdir()
    f = d / "طلاب.csv"
    f.write_bytes("الاسم,العمر\nأحمد,20\nمريم,22\n".encode("cp1256"))
    out, ctx = _run(registry, "io.read_csv", {}, {"path": str(f)})
    df = out["table"]
    assert list(df.columns) == ["الاسم", "العمر"]
    assert df["العمر"].sum() == 42
    assert ctx.extra["detected"]["encoding"] == "cp1256"


def test_read_missing_file_is_friendly(registry, tmp_path):
    with pytest.raises(NodeError) as e:
        _run(registry, "io.read_csv", {}, {"path": str(tmp_path / "nope.csv")})
    assert e.value.code == "file_not_found" and e.value.fix


def test_read_same_separator_and_decimal_rejected(registry, tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(NodeError) as e:
        _run(registry, "io.read_csv", {}, {"path": str(f), "decimal": ",", "delimiter": ","})
    assert e.value.code == "ambiguous_format"


def test_read_empty_file(registry, tmp_path):
    f = tmp_path / "e.csv"
    f.write_text("", encoding="utf-8")
    with pytest.raises(NodeError):
        _run(registry, "io.read_csv", {}, {"path": str(f)})


# ---------- explore.describe ----------


def test_describe_hand_computed(registry):
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0, 5.0], "label": list("abcde")})
    out, _ = _run(registry, "explore.describe", {"table": df})
    r = out["table"].iloc[0]
    assert list(out["table"]["variable"]) == ["x"]  # text column skipped
    assert r["n"] == 5 and r["missing"] == 0
    assert r["mean"] == pytest.approx(3.0)
    assert r["sd"] == pytest.approx(math.sqrt(2.5))
    assert r["se"] == pytest.approx(math.sqrt(2.5) / math.sqrt(5))
    assert (r["q1"], r["median"], r["q3"]) == (2.0, 3.0, 4.0)
    assert r["skewness"] == pytest.approx(0.0, abs=1e-12)
    assert r["kurtosis"] == pytest.approx(-1.2)  # G2 of a discrete uniform 1..5
    assert "x: mean 3.00 (SD 1.58)" in out["text"]


def test_describe_g1_g2_match_textbook_formula(registry):
    x = np.array([2, 4, 4, 4, 5, 5, 7, 9, 12, 3.5])
    n = x.size
    m2 = ((x - x.mean()) ** 2).mean()
    m3 = ((x - x.mean()) ** 3).mean()
    m4 = ((x - x.mean()) ** 4).mean()
    g1, g2 = m3 / m2**1.5, m4 / m2**2 - 3
    big_g1 = g1 * math.sqrt(n * (n - 1)) / (n - 2)
    big_g2 = (n - 1) / ((n - 2) * (n - 3)) * ((n + 1) * g2 + 6)
    out, _ = _run(registry, "explore.describe", {"table": pd.DataFrame({"x": x})})
    r = out["table"].iloc[0]
    assert r["skewness"] == pytest.approx(big_g1, rel=1e-10)
    assert r["kurtosis"] == pytest.approx(big_g2, rel=1e-10)


def test_describe_missing_and_tiny(registry):
    df = pd.DataFrame({"x": [1.0, None, 3.0]})
    out, ctx = _run(registry, "explore.describe", {"table": df})
    r = out["table"].iloc[0]
    assert r["n"] == 2 and r["missing"] == 1
    assert r["skewness"] is None or pd.isna(r["skewness"])
    assert ctx.warnings


def test_describe_errors(registry):
    with pytest.raises(NodeError):
        _run(registry, "explore.describe", {"table": pd.DataFrame({"a": ["x"]})})
    with pytest.raises(NodeError):
        _run(registry, "explore.describe", {"table": pd.DataFrame({"a": [1]})}, {"columns": ["zz"]})


# ---------- viz.histogram ----------


def test_histogram_counts_sum_to_n(registry):
    df = pd.read_csv(STUDENTS)
    out, ctx = _run(registry, "viz.histogram", {"table": df}, {"column": "study_hours"})
    bins = out["bins"]
    assert bins["count"].sum() == df["study_hours"].notna().sum()
    assert bins["bin_start"].iloc[0] == df["study_hours"].min()
    assert bins["bin_end"].iloc[-1] == df["study_hours"].max()
    spec = out["chart"]
    assert spec["$schema"].startswith("https://vega.github.io/schema/vega-lite/")
    assert len(spec["data"]["values"]) == len(bins)
    assert "study_hours" in ctx.extra["interpretation"]


def test_histogram_fixed_bins_and_default_column(registry):
    df = pd.DataFrame({"t": ["a", "b", "c", "d"], "v": [0.0, 1.0, 2.0, 3.0]})
    out, ctx = _run(registry, "viz.histogram", {"table": df}, {"bins_rule": "count", "bins": 3})
    assert out["bins"]["count"].tolist() == [1, 1, 2]  # last bin is closed on the right
    assert any("showing 'v'" in w for w in ctx.warnings)


def test_histogram_errors(registry):
    with pytest.raises(NodeError):
        _run(registry, "viz.histogram", {"table": pd.DataFrame({"a": ["x"]})})
    with pytest.raises(NodeError):
        _run(registry, "viz.histogram", {"table": pd.DataFrame({"a": [1.0]})}, {"column": "zz"})
