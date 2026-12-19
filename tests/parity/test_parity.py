"""Generated code reproduces StatFlow's numbers at the level each manifest declares (brief §6.3, ADR 0024)."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from statflow_core.codegen.inspect import claims_for
from statflow_core.nodes.registry import get_registry
from statflow_core.nodes.validation import matches
from tests.parity.harness import LANGS, Outcome, compare_tables, load_cases, rscript, run_all, run_case

CASES = load_cases()
JOBS = [(c["id"], lang) for c in CASES for lang in LANGS]


@pytest.fixture(scope="module")
def outcomes() -> dict[tuple[str, str], Outcome]:
    return {(o.case, o.lang): o for o in run_all(CASES)}


@pytest.mark.parametrize(("case_id", "lang"), JOBS, ids=[f"{c}-{lang}" for c, lang in JOBS])
def test_parity(outcomes: dict[tuple[str, str], Outcome], case_id: str, lang: str) -> None:
    o = outcomes[(case_id, lang)]
    if o.skipped:
        pytest.skip(o.skipped)
    if not o.enforced:
        return  # approximate or not declared: measured for the report only
    assert o.error is None, f"{case_id} [{lang}] script failed:\n{o.error}"
    worst = {k: v for k, v in o.diffs.items() if v > (o.tolerance or 0.0)}
    assert not worst, f"{case_id} [{lang}] claims {o.level} ({o.tolerance:g}); differences: {worst}"


def test_every_claim_has_a_case() -> None:
    """A manifest may claim exact/tolerance only for settings a parity case runs."""
    registry = get_registry()
    missing = []
    for manifest in registry.all():
        for lang in LANGS:
            for c in claims_for(manifest, lang):
                if c["level"] not in ("exact", "tolerance"):
                    continue
                when = c.get("when") or {}
                covered = False
                for case in CASES:
                    if case["node"] != manifest.id:
                        continue
                    has_lang = any(lang in v for v in (case.get("compare") or {}).values()) or case.get(
                        "table"
                    )
                    params = manifest.resolve_params(case.get("params", {}))
                    if has_lang and all(matches(params.get(k), v) for k, v in when.items()):
                        covered = True
                        break
                if not covered:
                    missing.append(f"{manifest.id} [{lang}] when {when}")
    assert not missing, "claims without a parity case:\n" + "\n".join(missing)


def test_claims_are_well_formed() -> None:
    for manifest in get_registry().all():
        for lang in LANGS:
            for c in claims_for(manifest, lang):
                if c["level"] == "tolerance":
                    assert 0 < c["tolerance"] < 0.01, manifest.id
                if c["level"] == "approximate":
                    assert c.get("note"), f"{manifest.id} [{lang}]: say what differs"


def test_harness_detects_a_wrong_number() -> None:
    case = next(c for c in CASES if c["id"] == "t_test_welch")
    wrong = {**case, "id": "wrong", "compare": {"p": {"python": "{out}.pvalue * 1.000001"}}}
    o = run_case(wrong, "python")
    assert o.diffs["p"] > 1e-8 and not o.passed
    swapped = {**case, "id": "swapped", "compare": {"p": {"python": "{out}.statistic"}}}
    assert not run_case(swapped, "python").passed


def test_table_comparison_catches_order_and_values() -> None:
    a = pd.DataFrame({"x": [1.0, 2.0], "g": ["a", "b"]})
    assert max(compare_tables(a, a.copy()).values()) == 0
    assert math.isinf(max(compare_tables(a, a.iloc[::-1].reset_index(drop=True)).values()))
    assert compare_tables(a, pd.DataFrame({"x": [1.0, 2.0000001], "g": ["a", "b"]}))["x"] > 1e-8
    assert math.isinf(compare_tables(a, a.iloc[:1]).get("shape", 0))


def test_r_found_when_ci_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    if os.environ.get("STATFLOW_REQUIRE_R"):
        assert rscript(), "the parity job must run the R side"
