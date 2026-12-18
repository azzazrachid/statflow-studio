"""DAG executor: ordering, validation, caching and reproducible hashes."""

from __future__ import annotations

import shutil

import pytest

from statflow_core.graph import Executor, OutputCache, Workflow, WorkflowError
from statflow_core.graph.hashing import canonical, node_hash

from ..conftest import STUDENTS, wf


def pipeline(path: str = "sample://students.csv", column: str = "study_hours") -> Workflow:
    return Workflow.model_validate(
        wf(
            [
                {"id": "read", "type": "io.read_csv", "params": {"path": path}},
                {"id": "desc", "type": "explore.describe"},
                {"id": "hist", "type": "viz.histogram", "params": {"column": column}},
            ],
            [("read", "table", "desc", "table"), ("read", "table", "hist", "table")],
        )
    )


def test_run_full_pipeline(executor):
    res = executor.run(pipeline())
    assert {r.status for r in res.values()} == {"done"}
    assert res["desc"].outputs["table"].shape[0] == 5  # age, study_hours, attendance, math_score, final_grade
    preview = res["read"].to_dict()["outputs"]["table"]
    assert preview["n_rows"] == 300 and len(preview["rows"]) == 100 and preview["truncated"]


def test_second_run_is_cached_and_identical(executor):
    first = executor.run(pipeline())
    second = executor.run(pipeline())
    assert {r.status for r in second.values()} == {"cached"}
    assert {k: r.hash for k, r in first.items()} == {k: r.hash for k, r in second.items()}


def test_param_change_invalidates_only_downstream(executor):
    executor.run(pipeline())
    res = executor.run(pipeline(column="attendance"))
    assert res["read"].status == "cached"
    assert res["desc"].status == "cached"
    assert res["hist"].status == "done"


def test_hashes_survive_fresh_process_and_moved_file(registry, tmp_path):
    """Re-opening a project elsewhere must give identical hashes (H3: identical re-run)."""
    moved = tmp_path / "copie déplacée" / "students.csv"
    moved.parent.mkdir()
    shutil.copy(STUDENTS, moved)
    a = Executor(registry, OutputCache()).run(pipeline(str(STUDENTS)))
    b = Executor(registry, OutputCache()).run(pipeline(str(moved)))
    assert {k: r.hash for k, r in a.items()} == {k: r.hash for k, r in b.items()}


def test_file_content_change_changes_hash(registry, tmp_path):
    f = tmp_path / "d.csv"
    f.write_text("x\n1\n2\n", encoding="utf-8")
    ex = Executor(registry, OutputCache())
    w = Workflow.model_validate(wf([{"id": "r", "type": "io.read_csv", "params": {"path": str(f)}}]))
    h1 = ex.run(w)["r"].hash
    f.write_text("x\n1\n3\n", encoding="utf-8")
    r2 = ex.run(w)["r"]
    assert r2.status == "done" and r2.hash != h1


def test_targets_run_only_ancestors(executor):
    res = executor.run(pipeline(), targets=["desc"])
    assert set(res) == {"read", "desc"}


def test_upstream_error_skips_children(executor, tmp_path):
    res = executor.run(pipeline(str(tmp_path / "missing.csv")))
    assert res["read"].status == "error"
    assert res["read"].error["code"] == "file_not_found"
    assert res["desc"].status == "skipped"


def test_missing_input_is_reported(executor):
    w = Workflow.model_validate(wf([{"id": "d", "type": "explore.describe"}]))
    res = executor.run(w)
    assert res["d"].status == "error" and res["d"].error["code"] == "missing_input"


def test_cycle_rejected(executor):
    w = Workflow.model_validate(
        wf(
            [{"id": "a", "type": "explore.describe"}, {"id": "b", "type": "explore.describe"}],
            [("a", "table", "b", "table"), ("b", "table", "a", "table")],
        )
    )
    with pytest.raises(WorkflowError, match="loop"):
        executor.run(w)


def test_type_mismatch_rejected(executor):
    w = Workflow.model_validate(
        wf(
            [
                {"id": "r", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
                {"id": "h", "type": "viz.histogram"},
                {"id": "d", "type": "explore.describe"},
            ],
            [("r", "table", "h", "table"), ("h", "chart", "d", "table")],
        )
    )
    with pytest.raises(WorkflowError, match="Cannot connect"):
        executor.run(w)


def test_unknown_node_and_port(executor):
    with pytest.raises(WorkflowError):
        executor.run(Workflow.model_validate(wf([{"id": "x", "type": "no.such"}])))
    w = Workflow.model_validate(
        wf(
            [{"id": "r", "type": "io.read_csv"}, {"id": "d", "type": "explore.describe"}],
            [("r", "nope", "d", "table")],
        )
    )
    with pytest.raises(WorkflowError):
        executor.run(w)


def test_bad_parameter_is_node_error(executor):
    w = pipeline()
    w.nodes[2].params["bins"] = 9999
    res = executor.run(w)
    assert res["hist"].status == "error" and res["hist"].error["code"] == "invalid_parameter"


def test_canonical_and_hash_are_deterministic():
    assert canonical({"b": 1.0, "a": [2.5, float("nan")]}) == '{"a":[2.5,"NaN"],"b":1}'
    h1 = node_hash("t", "1.0.0", {"a": 1, "b": 2}, [], ["p"])
    h2 = node_hash("t", "1.0.0", {"b": 2, "a": 1}, [], ["p"])
    assert h1 == h2 and len(h1) == 64
    assert node_hash("t", "1.0.1", {"a": 1, "b": 2}, [], ["p"]) != h1
