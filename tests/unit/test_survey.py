"""Survey toolbox: reverse coding, scale scores, reliability, factor analysis and survey-export import."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from statflow_core.data.meta import get_meta, set_meta
from statflow_core.nodes.types import NodeError

from ..conftest import SURVEY, run_node

SAT = ["sat1", "sat2", "sat3", "sat4"]
ITEMS = [*SAT, "wl1", "wl2", "wl3", "wl4"]
SCALE = ["Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree"]


@pytest.fixture(scope="module")
def survey() -> pd.DataFrame:
    return pd.read_csv(SURVEY)


# ----------------------------------------------------------------------------- reverse coding
def test_reverse_items_adds_reversed_copy_with_flipped_labels(survey):
    df = survey.copy()
    set_meta(df, value_labels={"sat3": {1: "Strongly disagree", 5: "Strongly agree"}})
    out, info = run_node("survey.reverse_items", {"table": df}, {"items": ["sat3"]})
    t = out["table"]
    ok = df["sat3"].notna()
    assert (t.loc[ok, "sat3_r"] == 6 - df.loc[ok, "sat3"]).all()
    assert t["sat3_r"].isna().sum() == df["sat3"].isna().sum()
    assert get_meta(t)["value_labels"]["sat3_r"] == {5: "Strongly disagree", 1: "Strongly agree"}
    assert "1–5" in info.extra["interpretation"]


def test_reverse_items_warns_when_range_comes_from_data_and_rejects_out_of_range(survey):
    _, info = run_node("survey.reverse_items", {"table": survey}, {"items": ["sat3"], "mode": "replace"})
    assert any("taken from the answers" in w for w in info.warnings)
    with pytest.raises(NodeError, match="outside 1–4"):
        run_node(
            "survey.reverse_items", {"table": survey}, {"items": ["sat3"], "scale_min": 1, "scale_max": 4}
        )


# ----------------------------------------------------------------------------- scale scores
def test_scale_score_mean_with_minimum_answered():
    df = pd.DataFrame(
        {"a": [1, 2, None, None], "b": [3, 4, 5, None], "c": [5, None, 3, 2], "d": [1, 2, 3, 4]}
    )
    out, info = run_node(
        "survey.scale_score", {"table": df}, {"items": ["a", "b", "c", "d"], "name": "score"}
    )
    s = out["table"]["score"]
    assert s.iloc[0] == pytest.approx(2.5)
    assert s.iloc[1:].isna().all()  # 80 % of 4 items = all 4 must be answered
    assert "3 respondent(s) answered too few items" in info.extra["interpretation"]
    out, _ = run_node(
        "survey.scale_score",
        {"table": df},
        {"items": ["a", "b", "c", "d"], "name": "score", "min_answered": 0.75},
    )
    assert out["table"]["score"].tolist()[:3] == pytest.approx([2.5, 8 / 3, 11 / 3])
    assert pd.isna(out["table"]["score"].iloc[3])


def test_scale_score_prorated_sum_and_invalid_name():
    df = pd.DataFrame({"a": [1, 2], "b": [3, None], "c": [5, 3]})
    out, _ = run_node(
        "survey.scale_score",
        {"table": df},
        {"items": ["a", "b", "c"], "name": "total", "method": "sum", "min_answered": 0.6},
    )
    assert out["table"]["total"].tolist() == pytest.approx([9.0, 7.5])
    with pytest.raises(NodeError, match="valid variable name"):
        run_node("survey.scale_score", {"table": df}, {"items": ["a", "b"], "name": "2 bad"})


# ----------------------------------------------------------------------------- reliability
def test_reliability_flags_unreversed_item_and_offers_fix(survey):
    out, info = run_node("survey.reliability", {"table": survey}, {"items": SAT})
    rep = out["report"]
    assert rep.values["items.sat3.r_drop"] < 0
    status = {c.id: c.status for c in rep.checks}
    assert status["same_direction"] == "red"
    assert rep.alternatives[0]["node"] == "survey.reverse_items"
    assert rep.alternatives[0]["params"]["items"] == ["sat3"]
    assert "reversed" in rep.explanation
    assert any("left out" in w for w in info.warnings)


def test_reliability_after_reverse_is_acceptable(survey):
    out, _ = run_node(
        "survey.reliability",
        {"table": survey},
        {"items": SAT, "reverse": ["sat3"], "scale_min": 1, "scale_max": 5},
    )
    rep = out["report"]
    assert 0.7 <= rep.values["alpha"] < 0.8 and rep.answer.startswith("The scale's reliability is acceptable")
    assert {c.status for c in rep.checks} == {"green"}
    assert list(out["table"]["item"]) == ["sat1", "sat2", "sat3 (reversed)", "sat4"]


def test_reliability_needs_two_varying_items():
    with pytest.raises(NodeError, match="at least 2 items"):
        run_node("survey.reliability", {"table": pd.DataFrame({"a": [1, 2]})}, {"items": ["a"]})
    with pytest.raises(NodeError, match="same answer everywhere"):
        run_node(
            "survey.reliability",
            {"table": pd.DataFrame({"a": [1, 2, 3], "b": [2, 2, 2]})},
            {"items": ["a", "b"]},
        )


# ----------------------------------------------------------------------------- factor analysis
def test_efa_finds_two_factors_by_parallel_analysis(survey):
    out, _ = run_node("survey.efa", {"table": survey}, {"items": ITEMS})
    rep = out["report"]
    v = rep.values
    assert v["n_factors"] == 2 and v["suggested"] == 2
    assert rep.answer.startswith("The 8 items group into 2 factors: F1 (wl")
    loads = out["table"].set_index("item")
    assert set(loads[loads["F1"].abs() >= 0.4].index) == {"wl1", "wl2", "wl3", "wl4"}
    assert set(loads[loads["F2"].abs() >= 0.4].index) == set(SAT)
    assert loads.loc["sat3", "F2"] < 0  # negatively worded item loads negatively
    assert {c.id: c.status for c in rep.checks}["kmo"] == "green"
    assert rep.charts and rep.charts[0]["mark"]["type"] == "line"
    assert any(t.title == "Factor correlations" for t in rep.tables)


def test_efa_is_deterministic_and_validates_factor_count(survey):
    a, _ = run_node("survey.efa", {"table": survey}, {"items": ITEMS})
    b, _ = run_node("survey.efa", {"table": survey}, {"items": ITEMS})
    assert a["report"].values == b["report"].values
    with pytest.raises(NodeError, match="too many"):
        run_node("survey.efa", {"table": survey}, {"items": ITEMS, "n_factors": 5})
    with pytest.raises(NodeError, match="at least 3 items"):
        run_node("survey.efa", {"table": survey}, {"items": ["sat1", "sat2"]})


def test_efa_varimax_has_no_factor_correlations(survey):
    out, _ = run_node("survey.efa", {"table": survey}, {"items": ITEMS, "rotation": "varimax"})
    assert not [k for k in out["report"].values if k.startswith("phi.")]


def test_psychometrics_recovers_known_structure():
    from statflow_core.stats import psychometrics as P

    lam = np.array([[0.8, 0], [0.7, 0], [0.6, 0], [0, 0.8], [0, 0.7], [0, 0.6]])
    R = lam @ lam.T
    np.fill_diagonal(R, 1)
    fit = P.organise(P.rotate(P.minres(R, 2).loadings, "varimax"))
    got = np.abs(fit.loadings)
    assert np.allclose(np.sort(got.max(axis=1)), np.sort(lam.max(axis=1)), atol=1e-4)
    assert P.omega_total(R[:3, :3])[0] == pytest.approx(2.1**2 / (2.1**2 + 3 - 1.49), abs=1e-6)


# ----------------------------------------------------------------------------- survey exports
def _answers(rng: np.random.Generator, n: int) -> list[str]:
    return list(rng.choice(SCALE, size=n))


def test_read_limesurvey_export(odd_dir):
    rng = np.random.default_rng(1)
    n = 12
    df = pd.DataFrame(
        {
            "id": range(1, n + 1),
            "submitdate": ["2026-05-01 10:00:00"] * (n - 1) + [""],
            "lastpage": [3] * n,
            "startlanguage": ["fr"] * n,
            "seed": rng.integers(1, 10**6, n),
            "AGE. Quel est votre âge ?": rng.integers(18, 40, n),
            "SAT[SQ001]. Le cours est intéressant": _answers(rng, n),
            "SAT[SQ002]. J'apprends beaucoup": _answers(rng, n),
            "SAT[SQ002]Time": rng.random(n),
            "groupTime12": rng.random(n),
            "FAC. Faculté": rng.choice(["Sciences", "Lettres"], n),
        }
    )
    path = odd_dir / "export LimeSurvey é.csv"
    df.to_csv(path, index=False, sep=";", encoding="utf-8")
    out, info = run_node("survey.read_survey", {}, {"path": str(path)})
    t = out["table"]
    assert list(t.columns) == ["respondent", "AGE", "SAT_SQ001", "SAT_SQ002", "FAC"]
    meta = get_meta(t)
    assert meta["labels"]["SAT_SQ001"] == "Le cours est intéressant"
    assert (
        meta["value_labels"]["SAT_SQ001"][5] == "Strongly agree" or 5 not in meta["value_labels"]["SAT_SQ001"]
    )
    assert meta["measure"]["SAT_SQ002"] == "ordinal"
    expected = pd.Series(df["SAT[SQ001]. Le cours est intéressant"]).map(
        {s: i + 1 for i, s in enumerate(SCALE)}
    )
    assert t["SAT_SQ001"].tolist() == expected.tolist()
    assert "LimeSurvey" in info.extra["interpretation"] and "6 technical" in info.extra["interpretation"]
    assert any("incomplete" in w for w in info.warnings)
    complete, _ = run_node("survey.read_survey", {}, {"path": str(path), "complete_only": True})
    assert len(complete["table"]) == n - 1


def test_read_kobo_export_with_arabic_answers(odd_dir):
    rng = np.random.default_rng(2)
    n = 10
    ar = ["أبدا", "نادرا", "أحيانا", "غالبا", "دائما"]
    df = pd.DataFrame(
        {
            "start": ["2026-05-01T10:00:00"] * n,
            "end": ["2026-05-01T10:10:00"] * n,
            "deviceid": ["x"] * n,
            "group_a/q1": rng.choice(ar, n),
            "group_a/q2": rng.choice(ar, n),
            "group_b/age": rng.integers(18, 60, n),
            "_id": range(100, 100 + n),
            "_uuid": [f"u{i}" for i in range(n)],
            "_submission_time": ["2026-05-01T10:11:00"] * n,
            "_index": range(1, n + 1),
        }
    )
    path = odd_dir / "kobo مسح.csv"
    df.to_csv(path, index=False, encoding="utf-8")
    out, info = run_node("survey.read_survey", {}, {"path": str(path)})
    t = out["table"]
    assert list(t.columns) == ["q1", "q2", "age", "respondent"]
    assert t["q1"].tolist() == [ar.index(v) + 1 for v in df["group_a/q1"]]
    assert get_meta(t)["labels"]["q1"] == "group_a/q1"
    assert "KoboToolbox" in info.extra["interpretation"]


def test_read_survey_keeps_text_when_asked(odd_dir):
    path = odd_dir / "forms.csv"
    pd.DataFrame({"q": SCALE * 2, "name": list("abcdefghij")}).to_csv(path, index=False)
    out, _ = run_node("survey.read_survey", {}, {"path": str(path), "convert_answers": False})
    assert out["table"]["q"].tolist() == SCALE * 2
    out, info = run_node("survey.read_survey", {}, {"path": str(path)})
    assert (
        out["table"]["q"].tolist() == [1, 2, 3, 4, 5] * 2 and "survey export" in info.extra["interpretation"]
    )
