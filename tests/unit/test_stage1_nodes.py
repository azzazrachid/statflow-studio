"""Stage 1 node ports: Read CSV, Describe, t-test, logistic regression (new options keep old results)."""

from __future__ import annotations

import pandas as pd
import pytest

from statflow_core.nodes.registry import get_registry
from statflow_core.nodes.types import NodeContext, NodeError
from statflow_core.paths import sample_data_dir

REG = get_registry()
STUDENTS = sample_data_dir() / "students.csv"


def _run(node, inputs, params):
    m = REG.get(node)
    ctx = NodeContext(node_id="n", manifest_dir=m.directory, data_dir=m.directory, manifest=m.data)
    return m.run_function()(inputs, m.resolve_params(params), ctx), ctx


def test_read_csv_missing_codes_skip_rows_and_fingerprint(odd_dir):
    path = odd_dir / "enquête données.csv"
    path.write_text(
        "Enquête 2026\nnote : brut\nâge;ville\n21;Alger\n-99;Oran\n30;inconnu\n", encoding="utf-8"
    )
    out, ctx = _run("io.read_csv", {}, {"path": str(path), "skip_rows": 2, "missing_codes": "-99, inconnu"})
    df = out["table"]
    assert list(df.columns) == ["âge", "ville"] and len(df) == 3
    assert df["âge"].isna().sum() == 1 and df["ville"].isna().sum() == 1
    assert pd.api.types.is_numeric_dtype(df["âge"])
    assert ctx.extra["missing_codes"] == {"codes": ["-99", "inconnu"], "n": 2}
    assert "2 values matching the missing codes" in ctx.extra["interpretation"]
    info = ctx.extra["file"]
    assert (
        info["name"] == path.name and info["size_bytes"] == path.stat().st_size and len(info["sha256"]) == 64
    )
    with pytest.raises(NodeError) as exc:
        _run("io.read_csv", {}, {"path": str(path), "skip_rows": 50})
    assert exc.value.code == "empty_file"


def test_read_csv_defaults_unchanged():
    out, ctx = _run("io.read_csv", {}, {"path": str(STUDENTS)})
    pd.testing.assert_frame_equal(out["table"], pd.read_csv(STUDENTS))
    assert "missing codes" not in ctx.extra["interpretation"]


def test_describe_ci_and_decimals():
    df = pd.read_csv(STUDENTS)
    base, _ = _run("explore.describe", {"table": df}, {"columns": ["final_grade"]})
    assert "ci_lower" not in base["table"].columns  # default output unchanged
    out, ctx = _run("explore.describe", {"table": df}, {"columns": ["final_grade"], "show_ci": True})
    row = out["table"].iloc[0]
    assert row["ci_lower"] < row["mean"] < row["ci_upper"] and ctx.extra["confidence"] == 0.95
    wide, _ = _run(
        "explore.describe", {"table": df}, {"columns": ["final_grade"], "show_ci": True, "confidence": "99%"}
    )
    assert wide["table"].iloc[0]["ci_lower"] < row["ci_lower"]
    rounded, _ = _run("explore.describe", {"table": df}, {"columns": ["final_grade"], "decimals": "1"})
    assert rounded["table"].iloc[0]["mean"] == round(base["table"].iloc[0]["mean"], 1)
    assert rounded["table"].iloc[0]["n"] == base["table"].iloc[0]["n"]


def test_tiny_groups_give_no_interval():
    df = pd.DataFrame({"x": [1.0, None]})
    out, _ = _run("explore.describe", {"table": df}, {"show_ci": True})
    assert pd.isna(out["table"].iloc[0]["ci_lower"])
