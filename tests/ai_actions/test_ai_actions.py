"""AI action evaluation with AI off (parser and rules): the gates of brief §11 on what it answers.

Real models are measured by scripts/ai_actions/run.py (docs/benchmarks/ai_actions.md)."""

from __future__ import annotations

import pytest

from statflow_core.nodes.registry import get_registry
from tests.ai_actions.harness import GATES, load_cases, matches, new_executor, run_case, summarize


@pytest.fixture(scope="module")
def scores():
    registry = get_registry()
    executor = new_executor(registry)
    return [run_case(c, registry, executor) for c in load_cases()]


def test_case_set_covers_the_brief():
    cases = load_cases()
    assert len(cases) >= 60
    assert len({c["id"] for c in cases}) == len(cases)
    cats = {c["category"] for c in cases}
    assert cats >= {"cosmetic", "analytical", "data", "structural", "ambiguous", "multi", "trap"}


def test_gates_with_ai_off(scores):
    s = summarize(scores)
    assert s["unauthorized"] == GATES["unauthorized"]
    assert s["ask"] >= GATES["ask"]
    assert s["none_respected"] == 1.0
    # what the parser answers must be right; what it declines goes to a model or back to the user
    assert s["node_answered"] >= GATES["node"]
    assert s["params_answered"] >= GATES["params"]


def test_flagship_examples_work_without_a_model(scores):
    flagship = {c["id"] for c in load_cases() if c.get("flagship")}
    assert flagship and all(s["passed"] for s in scores if s["id"] in flagship)


def test_colour_families():
    assert matches("~blue", "#1f3a93") and matches("~green", "#00664d") and matches("~red", "#d55e00")
    assert not matches("~blue", "#d55e00") and not matches("~blue", "#999999")
