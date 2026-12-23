"""The five study tasks (thesis protocol, Phase 4): Set A / Set B variants and their reference analyses.

The task texts are translated in ``i18n/``; here are the machine-readable definitions the engine uses to
check success and to record the method a participant actually used.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

TASK_IDS = ("T1", "T2", "T3", "T4", "T5")
SETS = ("A", "B")


@dataclass(frozen=True)
class TaskDef:
    id: str
    set: str
    dataset: str = ""  # the data file the task starts from
    template: str = ""  # the project a modification / reproduction task starts from
    node: str = ""  # the reference analysis node
    params: dict[str, Any] = field(default_factory=dict)  # the reference parameters
    target: dict[str, Any] = field(default_factory=dict)  # T4: parameters after the modification
    reproduce: bool = False  # T5: success is an identical re-run

    @property
    def expected(self) -> dict[str, Any]:
        return self.target or self.params


_A: dict[str, TaskDef] = {
    "T1": TaskDef(
        "T1",
        "A",
        dataset="sample://students.csv",
        node="stats.t_test_independent",
        params={"outcome": "final_grade", "group": "tutoring"},
    ),
    "T2": TaskDef(
        "T2",
        "A",
        dataset="sample://students.csv",
        node="stats.chi_square",
        params={"row": "track", "column": "satisfaction"},
    ),
    "T3": TaskDef(
        "T3",
        "A",
        dataset="sample://students.csv",
        node="stats.linear_regression",
        params={
            "outcome": "final_grade",
            "predictors": ["study_hours", "attendance", "tutoring"],
        },
    ),
    "T4": TaskDef(
        "T4",
        "A",
        template="compare_groups",
        node="stats.t_test_independent",
        target={"outcome": "math_score", "group": "tutoring"},
    ),
    "T5": TaskDef("T5", "A", template="thesis_chapter4", reproduce=True),
}

_B: dict[str, TaskDef] = {
    "T1": TaskDef(
        "T1",
        "B",
        dataset="sample://students.csv",
        node="stats.t_test_independent",
        params={"outcome": "math_score", "group": "gender"},
    ),
    "T2": TaskDef(
        "T2",
        "B",
        dataset="sample://students.csv",
        node="stats.chi_square",
        params={"row": "study_mode", "column": "satisfaction"},
    ),
    "T3": TaskDef(
        "T3",
        "B",
        dataset="sample://students.csv",
        node="stats.linear_regression",
        params={"outcome": "math_score", "predictors": ["study_hours", "attendance", "age"]},
    ),
    "T4": TaskDef(
        "T4",
        "B",
        template="relationships",
        node="stats.linear_regression",
        target={"predictors": ["study_hours", "attendance", "tutoring", "math_score"]},
    ),
    "T5": TaskDef("T5", "B", template="questionnaire", reproduce=True),
}

TASKS: dict[str, dict[str, TaskDef]] = {"A": _A, "B": _B}


def task(set_: str, task_id: str) -> TaskDef:
    if set_ not in TASKS:
        raise ValueError(f"Unknown set {set_!r}: expected A or B")
    if task_id not in TASKS[set_]:
        raise ValueError(f"Unknown task {task_id!r}: expected one of {', '.join(TASK_IDS)}")
    return TASKS[set_][task_id]


def methods_used(nodes: list[dict[str, Any]]) -> list[str]:
    """The node types of a workflow, sorted and without duplicates."""
    return sorted({str(n["type"]) for n in nodes if n.get("type")})


def matches_reference(nodes: list[dict[str, Any]], defn: TaskDef) -> bool:
    """Does the workflow contain the reference analysis (or the requested modification)?"""
    if defn.reproduce:
        return True  # T5 is judged by the identical re-run, not by the workflow shape
    expected = defn.expected
    return any(
        n.get("type") == defn.node and all((n.get("params") or {}).get(k) == v for k, v in expected.items())
        for n in nodes
    )


def task_success(defn: TaskDef, nodes: list[dict[str, Any]], identical_rerun: bool | None = None) -> bool:
    if defn.reproduce:
        return identical_rerun is True
    return matches_reference(nodes, defn)


def result_fingerprint(values: dict[str, Any]) -> str:
    """SHA-256 of the quoted values, independent of key order: equal results give equal fingerprints."""
    canonical = json.dumps(values, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def identical_rerun(first: dict[str, Any], second: dict[str, Any]) -> bool:
    return result_fingerprint(first) == result_fingerprint(second)
