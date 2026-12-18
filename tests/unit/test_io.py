"""Data readers: Excel, SPSS (labels), Stata, Parquet, SQLite — in a folder with non-ASCII characters."""

from __future__ import annotations

import sqlite3

import pandas as pd
import pyreadstat
import pytest

from statflow_core.data.meta import get_meta, measure_of
from statflow_core.data.preview import make_preview
from statflow_core.nodes.types import NodeError

from ..conftest import run_node

DF = pd.DataFrame(
    {"id": [1, 2, 3, 4], "score": [12.5, 14.0, None, 9.75], "ville": ["Alger", "Oran", "وهران", "Béjaïa"]}
)


def test_read_excel_first_and_named_sheet(odd_dir):
    f = odd_dir / "classeur.xlsx"
    with pd.ExcelWriter(f) as w:
        DF.to_excel(w, sheet_name="Feuille 1", index=False)
        DF.head(2).to_excel(w, sheet_name="autre", index=False)
    out, ctx = run_node("io.read_excel", {}, {"path": str(f)})
    pd.testing.assert_frame_equal(out["table"], DF, check_dtype=False)
    assert ctx.extra["sheets"] == ["Feuille 1", "autre"]
    assert any("2 sheets" in w for w in ctx.warnings)
    out, _ = run_node("io.read_excel", {}, {"path": str(f), "sheet": "autre"})
    assert len(out["table"]) == 2
    with pytest.raises(NodeError) as e:
        run_node("io.read_excel", {}, {"path": str(f), "sheet": "missing"})
    assert e.value.code == "unknown_sheet"


def test_read_excel_header_row_and_blank_columns(odd_dir):
    f = odd_dir / "décalé.xlsx"
    raw = pd.DataFrame([["Title", None], [None, None], ["a", "b"], [1, 2], [3, 4]])
    raw.to_excel(f, header=False, index=False)
    out, _ = run_node("io.read_excel", {}, {"path": str(f), "header_row": 3})
    assert list(out["table"].columns) == ["a", "b"]
    assert out["table"]["b"].tolist() == [2, 4]


def test_read_spss_labels_and_measures(odd_dir):
    f = odd_dir / "enquête.sav"
    df = pd.DataFrame(
        {"gender": [1.0, 2.0, 1.0, None], "satisfaction": [1.0, 3.0, 5.0, 4.0], "age": [20.0, 31, 45, 28]}
    )
    pyreadstat.write_sav(
        df,
        str(f),
        column_labels=["Gender of respondent", "Overall satisfaction", "Age in years"],
        variable_value_labels={
            "gender": {1.0: "Female", 2.0: "Male"},
            "satisfaction": {1.0: "Very low", 3.0: "Neutral", 5.0: "Very high"},
        },
        variable_measure={"gender": "nominal", "satisfaction": "ordinal", "age": "scale"},
    )
    out, _ = run_node("io.read_spss", {}, {"path": str(f)})
    t = out["table"]
    assert t["gender"].tolist()[:3] == ["Female", "Male", "Female"] and pd.isna(t["gender"].iloc[3])
    assert t["satisfaction"].cat.ordered
    assert list(t["satisfaction"].cat.categories) == ["Very low", "Neutral", "4.0", "Very high"]
    meta = get_meta(t)
    assert meta["labels"]["age"] == "Age in years"
    assert meta["value_labels"]["gender"] == {1.0: "Female", 2.0: "Male"}
    assert measure_of(t, "satisfaction") == "ordinal" and measure_of(t, "age") == "scale"
    cols = {c["name"]: c for c in make_preview(t)["columns"]}
    assert cols["age"]["label"] == "Age in years" and cols["gender"]["levels"] == ["Female", "Male"]
    raw, _ = run_node("io.read_spss", {}, {"path": str(f), "apply_labels": False})
    assert raw["table"]["gender"].tolist()[:2] == [1.0, 2.0]


def test_read_stata(odd_dir):
    f = odd_dir / "données.dta"
    pyreadstat.write_dta(
        pd.DataFrame({"g": [1, 2, 2], "y": [1.5, 2.5, 3.5]}),
        str(f),
        column_labels=["Group", "Outcome"],
        variable_value_labels={"g": {1: "A", 2: "B"}},
    )
    out, _ = run_node("io.read_stata", {}, {"path": str(f)})
    assert out["table"]["g"].tolist() == ["A", "B", "B"]
    assert get_meta(out["table"])["labels"]["y"] == "Outcome"


def test_read_parquet_and_column_subset(odd_dir):
    f = odd_dir / "table.parquet"
    DF.to_parquet(f)
    out, _ = run_node("io.read_parquet", {}, {"path": str(f)})
    pd.testing.assert_frame_equal(out["table"], DF, check_dtype=False)
    out, _ = run_node("io.read_parquet", {}, {"path": str(f), "columns": "score, ville"})
    assert list(out["table"].columns) == ["score", "ville"]
    with pytest.raises(NodeError):
        run_node("io.read_parquet", {}, {"path": str(f), "columns": "nope"})


def test_read_sqlite_table_query_and_read_only(odd_dir):
    f = odd_dir / "base.sqlite"
    con = sqlite3.connect(f)
    DF.to_sql("étudiants", con, index=False)
    DF.to_sql("other", con, index=False)
    con.close()
    with pytest.raises(NodeError) as e:
        run_node("io.read_sqlite", {}, {"path": str(f)})
    assert "2 tables" in e.value.why
    out, ctx = run_node("io.read_sqlite", {}, {"path": str(f), "table": "étudiants"})
    assert out["table"].shape == (4, 3) and ctx.extra["tables"] == ["other", "étudiants"]
    out, _ = run_node("io.read_sqlite", {}, {"path": str(f), "query": "SELECT ville FROM other WHERE id > 2"})
    assert out["table"]["ville"].tolist() == ["وهران", "Béjaïa"]
    with pytest.raises(NodeError) as e:
        run_node("io.read_sqlite", {}, {"path": str(f), "query": "DELETE FROM other"})
    assert e.value.code == "invalid_query"
    with pytest.raises(NodeError):  # read-only even if a write slips through the SELECT check
        run_node(
            "io.read_sqlite",
            {},
            {"path": str(f), "query": "WITH x AS (SELECT 1) INSERT INTO other SELECT * FROM other"},
        )


@pytest.mark.parametrize(
    "node", ["io.read_excel", "io.read_spss", "io.read_stata", "io.read_parquet", "io.read_sqlite"]
)
def test_readers_give_friendly_errors(node, odd_dir):
    with pytest.raises(NodeError) as e:
        run_node(node, {}, {"path": str(odd_dir / "missing.file")})
    assert e.value.code == "file_not_found"
    bad = odd_dir / "not-really.bin"
    bad.write_bytes(b"this is not a data file at all")
    with pytest.raises(NodeError) as e:
        run_node(node, {}, {"path": str(bad)})
    assert e.value.fix
