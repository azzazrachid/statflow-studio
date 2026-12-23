"""Data editing (the Data tab's spreadsheet): operations on the full table, saved as a new data file."""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.data.edit import apply_edits, same
from statflow_core.nodes.types import NodeError


@pytest.fixture
def table() -> pd.DataFrame:
    return pd.DataFrame({"name": ["a", "b", "c"], "score": [1.0, 2.0, 3.0]})


def test_set_values_and_count_real_changes(table: pd.DataFrame):
    out, changed = apply_edits(
        table,
        [
            {"op": "set", "row": 0, "column": "score", "value": "10"},
            {"op": "set", "row": 0, "column": "score", "value": "10"},  # no change the second time
            {"op": "set", "row": 1, "column": "name", "value": "bee"},
        ],
    )
    assert out.at[0, "score"] == 10.0 and out.at[1, "name"] == "bee"
    assert changed == 2
    with pytest.raises(NodeError, match="not a number"):
        apply_edits(table, [{"op": "set", "row": 0, "column": "score", "value": "lots"}])
    with pytest.raises(NodeError, match="does not exist"):
        apply_edits(table, [{"op": "set", "row": 9, "column": "score", "value": "1"}])


def test_formula_cells_use_the_row(table: pd.DataFrame):
    out, _ = apply_edits(
        table,
        [
            {"op": "set", "row": 0, "column": "score", "value": "4"},
            {"op": "set", "row": 0, "column": "score", "value": "=score * 2 + 1"},
        ],
    )
    assert out.at[0, "score"] == 9.0


def test_rows_and_columns(table: pd.DataFrame):
    out, changed = apply_edits(
        table,
        [
            {"op": "delete_row", "row": 1},
            {"op": "add_row", "values": {"name": "d", "score": "4"}},
            {"op": "add_column", "name": "double", "formula": "score * 2"},
            {"op": "delete_column", "column": "name"},
        ],
    )
    assert list(out.columns) == ["score", "double"]
    assert out["score"].tolist() == [1.0, 3.0, 4.0]
    assert out["double"].tolist() == [2.0, 6.0, 8.0]
    assert changed == 4
    with pytest.raises(NodeError, match="already exists"):
        apply_edits(table, [{"op": "add_column", "name": "score"}])


def test_same_is_missing_aware():
    assert same(float("nan"), float("nan")) and same(None, float("nan"))
    assert not same(1, 2) and same("x", "x")


def test_api_edits_and_saves_a_new_file():
    c = TestClient(create_app(token=""))
    workflow = {
        "nodes": [{"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}],
        "edges": [],
    }
    r = c.post(
        "/api/data/edit",
        json={
            "workflow": workflow,
            "node_id": "read",
            "edits": [
                {"op": "set", "row": 0, "column": "final_grade", "value": "20"},
                {"op": "add_column", "name": "grade_x2", "formula": "final_grade * 2"},
            ],
            "title": "Edited students",
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["changed"] == 2 and body["node"]["type"] == "io.read_csv"
    assert body["preview"]["kind"] == "table" and "grade_x2" in [
        c["name"] for c in body["preview"]["columns"]
    ]
    path = Path(body["path"])
    assert path.is_file() and path.parent.name == "edits"
    with path.open(encoding="utf-8") as f:
        first = next(csv.DictReader(f))
    assert first["final_grade"] == "20.0" and float(first["grade_x2"]) == 40.0
    # a preview that is no longer the current data is refused
    stale = c.post(
        "/api/data/edit",
        json={
            "workflow": workflow,
            "node_id": "read",
            "edits": [],
            "expected_hash": "0" * 64,
        },
    )
    assert stale.status_code == 409


def test_column_types_from_real_files_accept_edits():
    """Integer counts, labelled (SPSS) categories and yes/no columns: edits upcast instead of crashing."""
    df = pd.DataFrame(
        {
            "age": [20, 30],
            "group": pd.Categorical(["control", "treatment"]),
            "code": pd.Categorical([1, 2]),
            "passed": [True, False],
        }
    )
    out, changed = apply_edits(
        df,
        [
            {"op": "set", "row": 0, "column": "age", "value": "20.5"},
            {"op": "set", "row": 0, "column": "group", "value": "placebo"},
            {"op": "set", "row": 1, "column": "group", "value": "control"},
            {"op": "set", "row": 0, "column": "code", "value": "2"},
            {"op": "set", "row": 0, "column": "passed", "value": "false"},
            {"op": "add_row", "values": {"age": "41", "group": "other", "passed": "yes"}},
        ],
    )
    assert changed == 6
    assert out["age"].tolist()[:2] == [20.5, 30.0]
    assert out["group"].tolist() == ["placebo", "control", "other"]
    assert "control" in out["group"].cat.categories  # still a labelled column
    assert out.at[0, "code"] == 2  # an existing category, not the text "2"
    assert out["passed"].tolist()[:3] == [False, False, True]
    with pytest.raises(NodeError, match="true or false"):
        apply_edits(df, [{"op": "set", "row": 0, "column": "passed", "value": "maybe"}])


def test_malformed_operations_are_user_errors(table: pd.DataFrame):
    for bad in (
        {"op": "set", "column": "score", "value": "1"},
        {"op": "set", "row": "first", "column": "score", "value": "1"},
        {"op": "delete_row"},
        {"op": "rename"},
    ):
        with pytest.raises(NodeError):
            apply_edits(table, [bad])


def test_added_row_keeps_integer_and_boolean_types():
    df = pd.DataFrame({"age": [20, 30], "passed": [True, False]})
    out, _ = apply_edits(df, [{"op": "add_row", "values": {"age": "41", "passed": "no"}}])
    assert str(out["age"].dtype) == "int64" and out["age"].tolist() == [20, 30, 41]
    assert out["passed"].dtype == bool
    out, _ = apply_edits(df, [{"op": "add_row", "values": {}}])  # empty cells: missing values
    assert out["age"].isna().sum() == 1
