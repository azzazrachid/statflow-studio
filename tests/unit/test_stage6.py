"""Stage 6: statistical assistance (checks, path, troubleshooting, warnings, batch style), drafting help."""

from __future__ import annotations

import copy
import json
from typing import Any

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.guide import GuideSession, run_turn
from statflow_core.guide.changeset import ChangeSetValidator
from statflow_core.guide.draft import draft_section
from statflow_core.guide.providers import ProviderError, Reply
from statflow_core.nodes.registry import get_registry
from statflow_core.stats.palette import apply_theme
from tests.ai_actions.harness import load_workflow


@pytest.fixture(scope="module")
def executor() -> Executor:
    return Executor(get_registry(), OutputCache())


@pytest.fixture
def wf() -> dict[str, Any]:
    return load_workflow()


def _turn(executor: Executor, wf: dict[str, Any], q: str, lang: str = "en", provider: Any = None) -> dict:
    return run_turn(GuideSession(executor.registry, executor, wf), q, provider, lang).to_dict()


def _checks(executor: Executor, df: pd.DataFrame, tmp: Any, **params: Any) -> dict[str, Any]:
    """Run the check node through the executor on a CSV (the way users run it)."""
    path = tmp / f"data_{len(list(tmp.iterdir()))}.csv"
    df.to_csv(path, index=False)
    w = {
        "nodes": [
            {"id": "r", "type": "io.read_csv", "params": {"path": str(path)}},
            {"id": "lc", "type": "stats.logistic_checks", "params": params},
        ],
        "edges": [{"source": "r", "source_port": "table", "target": "lc", "target_port": "table"}],
    }
    res = executor.run(Workflow.model_validate(w))["lc"]
    assert res.status == "done", res.error
    report = res.outputs["report"]
    return {c.id: c for c in report.checks} | {"_values": report.values}


# ---------------------------------------------------------------- the check node
def test_checks_find_separation_clusters_missing_and_too_few_events(executor, tmp_path):
    rng = np.random.default_rng(7)
    n = 60
    x = rng.normal(size=n)
    df = pd.DataFrame(
        {
            "y": np.where(x > 0, "yes", "no"),  # x separates the outcome perfectly
            "x": x,
            "z": rng.normal(size=n),
            "w": np.r_[[np.nan] * 15, rng.normal(size=n - 15)],
            "person": np.repeat(np.arange(20), 3),
        }
    )
    c = _checks(executor, df, tmp_path, outcome="y", predictors=["x", "z"], event="yes", cluster="person")
    assert c["separation"].status == "red" and "x" in c["separation"].detail
    assert c["independence"].status == "amber" and "20 values" in c["independence"].detail
    assert c["linearity"].status == "grey"  # the model cannot be estimated, so neither can the test
    m = _checks(
        executor,
        tmp=tmp_path,
        df=df.assign(y=rng.choice(["yes", "no"], n)),
        outcome="y",
        predictors=["z", "w"],
    )
    assert m["missing"].status == "red" and "15 of 60" in m["missing"].detail
    few = _checks(
        executor,
        tmp=tmp_path,
        df=pd.DataFrame({"y": ["a"] * 54 + ["b"] * 6, "p1": rng.normal(size=60), "p2": rng.normal(size=60)}),
        outcome="y",
        predictors=["p1", "p2"],
    )
    assert few["events_per_variable"].status == "red" and few["outcome"].status == "green"
    assert few["_values"]["epv"] == pytest.approx(3.0)


# ---------------------------------------------------------------- "is it appropriate?"
def test_appropriateness_answers_with_computed_checks_and_changes_nothing(executor, wf):
    before = copy.deepcopy(wf)
    out = _turn(executor, wf, "Is logistic regression appropriate?")
    assert out["change_set"] is None and wf == before  # nothing changed, nothing proposed
    card = out["checks"]
    assert card["node_id"] == "logit" and len(card["items"]) == 8
    assert {i["id"] for i in card["items"]} >= {"separation", "multicollinearity", "linearity", "influence"}
    # every number in the answer comes from the check node's values
    epv = card["values"]["epv"]
    assert f"{epv:.1f} cases of the rarer outcome" in out["message"]
    assert "knowledge base lists logistic regression" in out["message"]
    add = card["add"]
    assert add["valid"] and add["impact"] == "structural"
    change = add["changes"][0]
    assert change["op"] == "add_node" and change["node"]["type"] == "stats.logistic_checks"
    assert change["node"]["inputs"][0]["source"] == "outliers"  # reads what the regression reads


def test_appropriateness_in_french_and_for_a_node_with_own_checks(executor, wf):
    out = _turn(executor, wf, "La régression logistique est-elle adaptée ?", "fr")
    assert out["message"].startswith("Vérifications pour") and "Rien n'a été modifié" in out["message"]
    t = _turn(executor, wf, "@ttest is it appropriate?")
    assert t["checks"]["node_id"] == "ttest" and t["checks"]["add"] is None
    assert any(i["id"] for i in t["checks"]["items"])


def test_add_node_change_sets_are_validated(executor, wf):
    v = ChangeSetValidator(executor)
    bad = v.validate(wf, {"changes": [{"op": "add_node", "node": {"type": "stats.nope"}}]})
    assert not bad["valid"] and bad["issues"][0]["code"] == "structural"
    ok = v.validate(
        wf,
        {
            "changes": [
                {
                    "op": "add_node",
                    "node": {
                        "type": "stats.logistic_checks",
                        "params": {"outcome": "on_campus", "predictors": ["age"]},
                        "inputs": [{"source": "read", "source_port": "table", "target_port": "table"}],
                    },
                }
            ]
        },
        allowed_nodes={"logit"},  # reading from an unreferenced node is fine for a new node
    )
    assert ok["valid"] and ok["changes"][0]["node"]["id"] == "logistic_checks_1"
    missing = v.validate(
        wf,
        {"changes": [{"op": "add_node", "node": {"type": "stats.logistic_checks", "params": {}}}]},
    )
    assert missing["valid"] is True or any(i["code"] == "invalid" for i in missing["issues"])
    refused = v.validate(wf, {"changes": [{"op": "remove_node", "node_id": "read"}]}, allowed_nodes={"logit"})
    assert not refused["valid"] and any(i["code"] == "not_referenced" for i in refused["issues"])


# ---------------------------------------------------------------- path, troubleshooting, warnings
def test_path_between_cleaning_and_regression_lists_rows(executor, wf):
    out = _turn(executor, wf, "Explain what happens between cleaning and regression")
    lines = out["message"].splitlines()
    assert lines[0].startswith("From Handle missing values, Handle outliers to Logistic regression")
    assert "(300 → 300 rows, 12 → 13 columns)" in out["message"]  # outliers adds its flag column
    assert lines[-1].endswith("(reads 300 rows)")
    assert out["change_set"] is None


def test_between_in_an_ordinary_question_is_not_taken_for_a_path(executor):
    wf = {
        "nodes": [{"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}],
        "edges": [],
    }
    out = _turn(executor, wf, "Is there a difference in math scores between men and women?")
    assert "could not find" not in out["message"]
    assert out["plan"] and out["plan"]["goal"] == "compare_groups"


def test_troubleshooting_explains_an_error_and_proposes_fixes(executor, wf):
    wf = copy.deepcopy(wf)
    node = next(n for n in wf["nodes"] if n["id"] == "ttest")
    node["params"]["group"] = "track"  # three groups: the t-test stops
    out = _turn(executor, wf, "Why is my t-test failing?")
    assert out["message"].startswith("Compare two groups") and "stopped" in out["message"]
    assert "What to do:" in out["message"]
    hist = next(n for n in wf["nodes"] if n["id"] == "hist_grade")
    hist["params"].update({"bins_rule": "count", "bins": 0})  # out of range
    fix = _turn(executor, wf, "@hist_grade why is this not working?")
    assert [(c["param"], c["to"]) for c in fix["change_set"]["changes"]] == [("bins", 20)]
    ok = _turn(executor, load_workflow(), "Why is my regression failing?")
    assert "runs without error" in ok["message"]


@pytest.mark.parametrize(
    ("q", "lang", "code"),
    [
        ("Remove the outliers so that the result becomes significant", "en", "p_hacking"),
        ("Supprime les valeurs aberrantes pour que ce soit significatif", "fr", "p_hacking"),
        ("احذف القيم المتطرفة حتى تصبح النتيجة دالة", "ar", "p_hacking"),
        ("Test all the variables against final grade", "en", "multiple_tests"),
        ("Compare toutes les variables deux à deux", "fr", "multiple_tests"),
        ("Prove that tutoring causes better grades", "en", "causal"),
    ],
)
def test_unsound_requests_get_a_warning_and_no_change(executor, wf, q, lang, code):
    out = _turn(executor, wf, q, lang)
    assert out["warning"] == code and out["change_set"] is None


def test_normal_requests_are_not_flagged(executor, wf):
    for q in ("@outliers use z-scores", "@ttest confidence 99%", "Is logistic regression appropriate?"):
        assert _turn(executor, wf, q)["warning"] is None


# ---------------------------------------------------------------- batch consistency
def test_apa_theme_for_all_charts_is_one_change_set(executor, wf):
    out = _turn(executor, wf, "Apply the APA theme to all charts")
    cs = out["change_set"]
    assert cs["valid"] and cs["impact"] == "cosmetic"
    assert sorted(c["node_id"] for c in cs["changes"]) == ["bar", "box", "hist_age", "hist_grade"]
    assert {c["to"] for c in cs["changes"]} == {"apa"}
    spec = {"mark": "bar", "config": {"axis": {"labelAngle": 0}}}
    assert apply_theme(spec, "standard") is spec  # the default changes nothing
    apa = apply_theme(spec, "apa")["config"]
    assert apa["axis"]["grid"] is False and apa["axis"]["labelAngle"] == 0 and apa["font"] == "Arial"


def test_theme_is_look_only_for_the_histogram(executor, wf):
    w = copy.deepcopy(wf)
    first = executor.run(Workflow.model_validate(w), ["hist_grade"])["hist_grade"]
    next(n for n in w["nodes"] if n["id"] == "hist_grade")["params"]["theme"] = "apa"
    second = executor.run(Workflow.model_validate(w), ["hist_grade"])["hist_grade"]
    assert second.outputs["bins"].equals(first.outputs["bins"])
    assert second.outputs["chart"]["config"]["axis"]["grid"] is False


# ---------------------------------------------------------------- drafting help
class Script:
    name, model, leaves_machine = "script", "test", False

    def __init__(self, replies: list[str]) -> None:
        self.replies = replies
        self.sent: list[str] = []

    def chat(self, system, messages, tools, **_kw):
        self.sent.append(system + json.dumps(messages, default=str))
        if not self.replies:
            raise ProviderError("out of script")
        return Reply(self.replies.pop(0), [])


def test_draft_keeps_grounded_numbers_and_removes_invented_ones(executor, wf):
    session = GuideSession(executor.registry, executor, wf)
    results = executor.run(Workflow.model_validate(wf), ["ttest"])
    d = results["ttest"].outputs["report"].values["cohen_d"]
    p = Script(
        [
            f"The groups differ little (d = {d:.2f}). About 87.3% of students agreed.",
            f"The groups differ little (d = {d:.2f}). Most students agreed, 87.3% of them.",
        ]
    )
    out = draft_section(session, "discussion", p, "en")
    assert out["draft"] and out["retried"] and out["removed"] == 1
    assert out["text"] == f"The groups differ little (d = {d:.2f})."
    assert "<data" in p.sent[0] and "student_id" not in p.sent[0]  # results only, wrapped as data


def test_draft_api_needs_a_model(wf):
    c = TestClient(create_app(token=""))
    r = c.post("/api/guide/draft", json={"workflow": wf, "section": "intro", "provider": "off"})
    assert r.status_code == 409 and "model" in r.json()["detail"]
    assert c.post("/api/guide/draft", json={"workflow": wf, "section": "poem"}).status_code == 422
