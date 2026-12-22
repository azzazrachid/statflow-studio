"""Existing workflows reproduce identical results after the next-phase changes (brief rule; ADR 0023)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from .snapshot import same, snapshot

BASELINE = json.loads((Path(__file__).parent / "baseline.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def current():
    return snapshot()


def test_same_workflows(current):
    # every baseline workflow is still run; workflows added later (new nodes need a run for their
    # translations) are extra and are not compared, as in test_identical_numbers_tables_and_sentences
    assert set(BASELINE) <= set(current)


@pytest.mark.parametrize("name", sorted(BASELINE))
def test_identical_numbers_tables_and_sentences(current, name):
    before, now = BASELINE[name], current[name]
    # every node of the baseline is still there and identical; nodes added to the test workflows later
    # (new node types need a run for their translations) are not part of the comparison
    assert set(before) <= set(now), f"nodes missing: {sorted(set(before) - set(now))}"
    for node_id, old in before.items():
        new = now[node_id]
        assert new["status"] == old["status"], node_id
        for port, value in old["outputs"].items():
            diffs = same(value, new["outputs"].get(port), f"{name}/{node_id}.{port}")
            assert not diffs, "\n".join(diffs[:10])
        assert new["interpretation"] == old["interpretation"], f"{name}/{node_id} sentence differs"
