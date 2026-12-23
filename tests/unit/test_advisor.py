"""Knowledge base, planner (AI off), Method Advisor and multiple-testing correction."""

from __future__ import annotations

import glob
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from statflow_core.advisor import knowledge
from statflow_core.advisor.engine import recommend, verify
from statflow_core.advisor.plan import Plan, plan_from_question
from statflow_core.advisor.profile import profile
from statflow_core.nodes.registry import NodeRegistry
from statflow_core.paths import toolbox_dirs
from statflow_core.stats.posthoc import adjust_p

from ..conftest import STUDENTS, run_node


@pytest.fixture(scope="module")
def students() -> pd.DataFrame:
    return pd.read_csv(STUDENTS)


@pytest.fixture(scope="module")
def prof(students):
    return profile(students)


# ----------------------------------------------------------------------------- knowledge base
def test_every_method_points_to_a_real_node_and_known_assumptions():
    reg = NodeRegistry().discover(toolbox_dirs())
    ids = {m.id for m in reg.all()}
    assumptions = knowledge.assumptions()
    goals = knowledge.goals()
    for goal, info in goals.items():
        assert set(info) == {"label"} and info["label"], goal  # a comma in a label must stay in the label
    for m in knowledge.methods():
        assert m["node"] in ids, m["id"]
        assert m["goal"] in goals, m["id"]
        for a in m.get("assumptions", []):
            assert a in assumptions, (m["id"], a)
        for target in (m.get("alternative_if_violated") or {}).values():
            knowledge.method(target)


def test_glossary_covers_every_node_term_in_three_languages():
    used = set()
    for f in glob.glob("toolboxes/*/nodes/*/node.yaml"):
        text = Path(f).read_text(encoding="utf-8")
        used |= set(yaml.safe_load(text)["help"].get("glossary") or [])
    for lang in ("en", "fr", "ar"):
        terms = knowledge.glossary(lang)
        assert used <= set(terms), (lang, sorted(used - set(terms)))
        assert all(t["term"] and t["definition"] for t in terms.values())
    assert set(knowledge.glossary("en")) == set(knowledge.glossary("ar")) == set(knowledge.glossary("fr"))


# ----------------------------------------------------------------------------- planner
@pytest.mark.parametrize(
    ("question", "goal", "roles"),
    [
        (
            "Do students who attended tutoring obtain better final grades?",
            "compare_groups",
            {"outcome": "final_grade", "group": "tutoring"},
        ),
        (
            "Are grades different between tracks?",
            "compare_groups",
            {"outcome": "final_grade", "group": "track"},
        ),
        (
            "Do men and women differ in math score?",
            "compare_groups",
            {"outcome": "math_score", "group": "gender"},
        ),
        (
            "Is satisfaction related to the study track?",
            "association",
            {"group": "satisfaction", "outcome": "track"},
        ),
        (
            "Is study time related to math score?",
            "correlation",
            {"outcome": "math_score", "predictors": ["study_hours"]},
        ),
        (
            "Does study_hours predict final grade?",
            "prediction",
            {"outcome": "final_grade", "predictors": ["study_hours"]},
        ),
        ("Is the mean final grade above 12?", "compare_to_value", {"outcome": "final_grade", "mu": 12.0}),
        ("Describe the age of students", "describe", {"variables": ["age"]}),
        ("How many participants do I need?", "planning", {}),
    ],
)
def test_planner_reads_common_questions(prof, question, goal, roles):
    plan = plan_from_question(question, prof)
    assert plan.goal == goal
    for k, v in roles.items():
        assert getattr(plan, k) == v, (k, plan)


def test_planner_reads_clustering_and_pca_questions(prof):
    cluster = plan_from_question("Cluster the students by math score, final grade and study hours", prof)
    assert cluster.goal == "clustering"
    assert set(cluster.variables) == {"math_score", "final_grade", "study_hours"}

    pca = plan_from_question(
        "Use principal component analysis on math score, final grade and study hours", prof
    )
    assert pca.goal == "dimension_reduction"
    assert set(pca.variables) == {"math_score", "final_grade", "study_hours"}


def test_planner_reads_survival_questions():
    df = pd.DataFrame(
        {
            "follow_up_months": [3.0, 5.5, 8.0, 12.0, 4.0, 9.0, 2.0, 6.0, 10.0, 7.0],
            "status": [1, 0, 1, 1, 0, 1, 0, 1, 1, 0],
            "tutoring": ["Yes", "No"] * 5,
        }
    )
    plan = plan_from_question("Survival: how long until the event, by tutoring?", profile(df))
    assert plan.goal == "survival"
    assert (plan.time, plan.event, plan.group) == ("follow_up_months", "status", "tutoring")


def test_planner_flags_causal_wording_and_design(prof):
    plan = plan_from_question("Does tutoring improve grades?", prof)
    assert plan.causal_words == ["improve"] and plan.observational
    assert not plan_from_question(
        "In our randomised experiment, does tutoring improve grades?", prof
    ).observational


def test_planner_never_uses_identifiers(prof):
    plan = plan_from_question("What predicts the final grade?", prof)
    assert "student_id" not in plan.predictors and plan.predictors


def test_planner_handles_french_and_arabic_wording():
    df = pd.DataFrame(
        {"note": np.r_[np.arange(10.0), np.arange(10.0) + 2], "groupe": ["A"] * 10 + ["B"] * 10}
    )
    p = profile(df)
    fr = plan_from_question("Les notes sont-elles différentes entre les groupes ?", p)
    assert (fr.goal, fr.outcome, fr.group) == ("compare_groups", "note", "groupe")
    df_ar = df.rename(columns={"note": "الدرجة", "groupe": "المجموعة"})
    ar = plan_from_question("هل يوجد فرق في الدرجة بين المجموعة؟", profile(df_ar))
    assert (ar.goal, ar.outcome, ar.group) == ("compare_groups", "الدرجة", "المجموعة")


def test_plan_round_trip_and_validation():
    plan = Plan(goal="compare_groups", outcome="y", group="g")
    assert Plan.from_dict(plan.to_dict()) == plan
    survival = Plan(goal="survival", time="follow_up", event="status", group="arm")
    assert Plan.from_dict(survival.to_dict()) == survival
    with pytest.raises(ValueError):
        Plan.from_dict({"goal": "astrology"})


# ----------------------------------------------------------------------------- advisor
def test_advisor_recommends_welch_and_lists_alternative(students, prof):
    plan = Plan(goal="compare_groups", outcome="final_grade", group="tutoring")
    rec = recommend(plan, students, prof)
    assert [o.id for o in rec.options] == ["welch_t", "mann_whitney"]
    best = rec.recommended
    assert best.node == "stats.t_test_independent" and best.params == {
        "outcome": "final_grade",
        "group": "tutoring",
    }
    assert {c["id"] for c in best.checks} >= {"normality_groups", "min_group_size"}
    assert best.chart == {"node": "viz.box_plot", "params": {"column": "final_grade", "group": "tutoring"}}


def test_advisor_switches_to_rank_test_when_small_groups_are_skewed():
    rng = np.random.default_rng(3)
    df = pd.DataFrame(
        {"y": np.r_[rng.exponential(1, 12) ** 3, rng.exponential(2, 12) ** 3], "g": ["a"] * 12 + ["b"] * 12}
    )
    rec = recommend(Plan(goal="compare_groups", outcome="y", group="g"), df)
    assert rec.recommended.id == "mann_whitney"
    assert "instead of Welch" in rec.recommended.reason
    assert next(o for o in rec.options if o.id == "welch_t").status == "red"


def test_advisor_picks_anova_for_three_groups_and_logistic_for_binary_outcome(students, prof):
    assert (
        recommend(
            Plan(goal="compare_groups", outcome="final_grade", group="track"), students, prof
        ).recommended.id
        == "anova"
    )
    rec = recommend(
        Plan(goal="prediction", outcome="tutoring", predictors=["math_score", "age"]), students, prof
    )
    assert rec.recommended.id == "logistic_regression"


def test_advisor_explains_when_nothing_fits(students, prof):
    rec = recommend(Plan(goal="compare_groups", outcome="track", group="gender"), students, prof)
    assert rec.options == [] and "nominal" in rec.problems[0]


def test_advisor_recommends_pca_and_kmeans(students, prof):
    pca = recommend(
        Plan(goal="dimension_reduction", variables=["math_score", "final_grade", "study_hours"]),
        students,
        prof,
    )
    assert pca.recommended.id == "pca"
    assert pca.recommended.params == {"variables": ["math_score", "final_grade", "study_hours"]}
    assert {c["id"] for c in pca.recommended.checks} == {"items_numeric", "sample_size_efa"}

    too_few = recommend(Plan(goal="dimension_reduction", variables=["math_score"]), students, prof)
    assert too_few.options == [] and "at least 2 variables" in too_few.problems[0]

    km = recommend(Plan(goal="clustering", variables=["math_score", "final_grade"]), students, prof)
    assert km.recommended.id == "kmeans"
    assert km.recommended.params == {"variables": ["math_score", "final_grade"]}


def test_advisor_lists_the_tree_for_prediction(students, prof):
    binary = recommend(Plan(goal="prediction", outcome="tutoring", predictors=["math_score"]), students, prof)
    assert binary.recommended.id == "logistic_regression"
    assert "decision_tree" in [o.id for o in binary.options]

    multi = recommend(
        Plan(goal="prediction", outcome="track", predictors=["math_score", "attendance"]),
        students,
        prof,
    )
    assert multi.recommended.id == "decision_tree"  # logistic regression needs a yes/no outcome


def test_advisor_recommends_survival_and_needs_time_and_event():
    df = pd.DataFrame(
        {
            "follow_up": [3.0, 5.5, 8.0, 12.0, 4.0, 9.0, 2.0, 6.0, 10.0, 7.0],
            "status": [1, 0, 1, 1, 0, 1, 0, 1, 1, 0],
            "arm": ["A", "B"] * 5,
        }
    )
    p = profile(df)
    rec = recommend(Plan(goal="survival", time="follow_up", event="status", group="arm"), df, p)
    assert rec.recommended.id == "survival"
    assert rec.recommended.params["duration"] == "follow_up"
    assert rec.recommended.params["event"] == "status"
    assert rec.recommended.params["group"] == "arm"

    missing = recommend(Plan(goal="survival", time="follow_up"), df, p)
    assert missing.options == [] and "event indicator" in missing.problems[0]


def test_unverified_method_is_marked(students):
    plan = Plan(goal="compare_groups", outcome="final_grade", group="tutoring")
    assert verify("stats.t_test_independent", {"outcome": "final_grade"}, plan, students).verified
    odd = verify("stats.chi_square", {"row": "track"}, plan, students)
    assert not odd.verified and "unverified" in odd.reason


# ----------------------------------------------------------------------------- multiple testing
P = [0.012, 0.0004, 0.049, 0.20, 0.031, 0.031]
R_P_ADJUST = {  # R 4.6.2: p.adjust(c(0.012, 0.0004, 0.049, 0.20, 0.031, 0.031), method)
    "holm": [0.06, 0.0024, 0.124, 0.2, 0.124, 0.124],
    "bonferroni": [0.072, 0.0024, 0.294, 1, 0.186, 0.186],
    "BH": [0.036, 0.0024, 0.0588, 0.2, 0.0465, 0.0465],
}


@pytest.mark.parametrize("method", list(R_P_ADJUST))
def test_adjust_p_matches_r(method):
    assert adjust_p(P, method) == pytest.approx(R_P_ADJUST[method], rel=1e-12)


def test_adjust_p_node_on_three_t_tests(students):
    reports = {}
    for i, outcome in enumerate(["math_score", "attendance", "final_grade"], 1):
        out, _ = run_node(
            "stats.t_test_independent", {"table": students}, {"outcome": outcome, "group": "tutoring"}
        )
        reports[f"test_{i}"] = out["report"]
    out, _ = run_node("stats.adjust_p", reports, {"method": "holm"})
    v = out["report"].values
    raw = [reports[f"test_{i}"].values["p"] for i in (1, 2, 3)]
    assert [v[f"p_adj.{i}"] for i in (1, 2, 3)] == pytest.approx(adjust_p(raw, "holm"))
    assert out["report"].answer.startswith(("None", "1 of", "2 of", "3 of"))


# ----------------------------------------------------------------------------- pitfall guardian
def _api():
    from fastapi.testclient import TestClient

    from statflow_core.api.app import create_app

    return TestClient(create_app(token=""))


def _tests_workflow(k: int, small: bool = False):
    from ..conftest import wf

    nodes = [{"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}]
    edges = []
    src = "read"
    if small:
        nodes.append({"id": "few", "type": "prep.filter", "params": {"condition": "age < 19"}})
        edges.append(("read", "table", "few", "table"))
        src = "few"
    for i, outcome in enumerate(["math_score", "attendance", "final_grade", "study_hours"][:k], 1):
        nodes.append(
            {
                "id": f"t{i}",
                "type": "stats.t_test_independent",
                "params": {"outcome": outcome, "group": "tutoring"},
            }
        )
        edges.append((src, "table", f"t{i}", "table"))
    return wf(nodes, edges)


def test_guardian_flags_many_uncorrected_tests_and_offers_a_wired_fix():
    body = _api().post("/api/advisor/pitfalls", json={"workflow": _tests_workflow(3)}).json()
    (p,) = [p for p in body["pitfalls"] if p["id"] == "multiple_testing"]
    assert p["nodes"] == ["t1", "t2", "t3"] and "14 %" in p["explain"]  # 1 − 0.95³ = 14.3 %
    assert p["fix"]["node"] == "stats.adjust_p" and [c["target_port"] for c in p["fix"]["connect"]] == [
        "test_1",
        "test_2",
        "test_3",
    ]
    two = _api().post("/api/advisor/pitfalls", json={"workflow": _tests_workflow(2)}).json()
    assert not [p for p in two["pitfalls"] if p["id"] == "multiple_testing"]


def test_guardian_is_quiet_once_tests_are_corrected():
    w = _tests_workflow(3)
    w["nodes"].append({"id": "adj", "type": "stats.adjust_p", "params": {}, "position": {"x": 0, "y": 0}})
    w["edges"] += [
        {"source": f"t{i}", "source_port": "report", "target": "adj", "target_port": f"test_{i}"}
        for i in (1, 2, 3)
    ]
    body = _api().post("/api/advisor/pitfalls", json={"workflow": w}).json()
    assert not [p for p in body["pitfalls"] if p["id"] == "multiple_testing"]


def test_guardian_flags_small_samples_and_causal_wording():
    from ..conftest import wf

    w = wf(
        [
            {"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}},
            {"id": "few", "type": "prep.filter", "params": {"condition": "age == 20"}},
            {
                "id": "t",
                "type": "stats.t_test_independent",
                "params": {"outcome": "final_grade", "group": "tutoring"},
            },
        ],
        [("read", "table", "few", "table"), ("few", "table", "t", "table")],
    )
    body = (
        _api()
        .post("/api/advisor/pitfalls", json={"workflow": w, "question": "Does tutoring improve grades?"})
        .json()
    )
    ids = {p["id"] for p in body["pitfalls"]}
    assert {"small_sample", "causal_language"} <= ids
    causal = next(p for p in body["pitfalls"] if p["id"] == "causal_language")
    assert '"improve"' in causal["explain"]


def test_guardian_flags_overlapping_predictors():
    from statflow_core.advisor.pitfalls import check_workflow
    from statflow_core.stats.report import Report

    class R:
        status = "done"
        outputs = {  # noqa: RUF012
            "report": Report(
                title="Linear regression", method="OLS", values={"p": 0.01, "n": 200, "coef.x1.vif": 12.5}
            )
        }

    found = check_workflow([{"id": "lm", "type": "stats.linear_regression"}], [], {"lm": R()})
    assert [(p.id, p.severity) for p in found] == [("multicollinearity", "red")]
    assert "x1" in found[0].explain and "12.5" in found[0].explain


# ----------------------------------------------------------------------------- API
def test_api_plan_and_recommend_on_sample_data():
    from ..conftest import wf

    w = wf([{"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}], [])
    c = _api()
    body = c.post(
        "/api/advisor/plan",
        json={
            "workflow": w,
            "node_id": "read",
            "question": "Do students who attended tutoring obtain better final grades?",
        },
    ).json()
    assert body["plan"]["outcome"] == "final_grade" and body["plan"]["group"] == "tutoring"
    assert body["recommendation"]["options"][0]["node"] == "stats.t_test_independent"
    assert {c["name"] for c in body["profile"]["columns"]} >= {"final_grade", "tutoring"}
    rec = c.post(
        "/api/advisor/recommend",
        json={
            "workflow": w,
            "node_id": "read",
            "plan": {"goal": "association", "group": "track", "outcome": "gender"},
        },
    ).json()
    assert rec["options"][0]["id"] == "chi_square"
    bad = c.post("/api/advisor/recommend", json={"workflow": w, "node_id": "read", "plan": {"goal": "magic"}})
    assert bad.status_code == 422
    gl = c.get("/api/knowledge/glossary?lang=ar").json()
    assert gl["language"] == "ar" and gl["terms"]["p_value"]["term"]
