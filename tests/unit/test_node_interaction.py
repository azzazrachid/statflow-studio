"""Node interaction (Stage 5): references and resolver, the deterministic command parser, change-set
validation (impact levels, stale values, unreferenced nodes, data summary), slash commands, the model's
change-set tools, and the API."""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.graph import Executor, OutputCache
from statflow_core.guide import GuideSession, run_turn
from statflow_core.guide.changeset import ChangeSetValidator
from statflow_core.guide.commands import COLOURS, parse
from statflow_core.guide.providers import ProviderError, Reply
from statflow_core.guide.references import resolve
from statflow_core.nodes.registry import get_registry
from tests.ai_actions.harness import load_workflow

REG = get_registry()


@pytest.fixture(scope="module")
def executor() -> Executor:
    return Executor(REG, OutputCache())


@pytest.fixture
def wf() -> dict[str, Any]:
    return load_workflow()


def _parse(wf: dict[str, Any], text: str, *nodes: str):
    mans = {n: REG.get(next(x for x in wf["nodes"] if x["id"] == n)["type"]) for n in nodes}
    return parse(text, mans, {n["id"]: n.get("params") or {} for n in wf["nodes"]})


def _changes(parsed) -> dict[tuple[str, str], Any]:
    return {(c["node_id"], c["param"]): c["to"] for c in parsed.changes}


# ---------------------------------------------------------------- references
def test_mentions_resolve_to_stable_ids_and_columns(wf):
    r = resolve("@hist_grade and @read.final_grade please", wf, REG)
    assert r.nodes == ["hist_grade"]
    assert r.columns == [{"node_id": "read", "column": "final_grade"}]
    assert r.text == "and please"


def test_label_mention_resolves_or_asks(wf):
    r = resolve("@LogisticRegression seed 1", wf, REG)
    assert r.nodes == ["logit"]
    r = resolve("@Histogram bins 30", wf, REG)
    assert r.nodes == []
    choices = r.ambiguous[0]["choices"]
    assert {c["id"] for c in choices} == {"hist_grade", "hist_age"}
    # duplicate labels are told apart by their variable
    assert {c["label"] for c in choices} == {"Histogram (final_grade)", "Histogram (age)"}


def test_mentions_survive_renaming(wf):
    wf = copy.deepcopy(wf)
    next(n for n in wf["nodes"] if n["id"] == "hist_age")["label"] = "Ages des élèves"
    assert resolve("@hist_age no grid", wf, REG).nodes == ["hist_age"]
    assert resolve('@"Ages des élèves" no grid', wf, REG).nodes == ["hist_age"]


def test_result_reference_and_commands(wf):
    assert resolve("#ttest.result", wf, REG).command == "explain"
    r = resolve("/check #ttest", wf, REG)
    assert (r.command, r.results) == ("check-assumptions", ["ttest"])
    assert resolve("/undo", wf, REG).command == "undo"
    assert resolve("/nonsense", wf, REG).command is None
    assert resolve("@nowhere bins 3", wf, REG).unknown == ["@nowhere"]


def test_natural_references(wf):
    assert resolve("make the histogram of age red", wf, REG).nodes == ["hist_age"]
    assert resolve("all charts without grid", wf, REG).nodes == ["hist_grade", "hist_age", "bar", "box"]
    assert resolve("all histograms 25 bins", wf, REG).nodes == ["hist_grade", "hist_age"]
    assert resolve("everything upstream of the logistic regression", wf, REG).nodes == [
        "read",
        "missing",
        "outliers",
    ]
    assert resolve("the node after the missing values step", wf, REG).nodes == ["outliers"]
    assert resolve("make the histogram red", wf, REG).ambiguous[0]["phrase"] == "histogram"
    # "test size" is a setting, not a reference to a test node
    assert resolve("test size 25%", wf, REG).nodes == []


# ---------------------------------------------------------------- parser
def test_flagship_histogram_command(wf):
    p = _parse(wf, "bins 30, colour dark blue, no grid", "hist_grade")
    assert p.complete
    assert _changes(p) == {
        ("hist_grade", "bins_rule"): "count",  # implied: bins only apply to a fixed number of bins
        ("hist_grade", "bins"): 30,
        ("hist_grade", "fill_color"): COLOURS["dark blue"],
        ("hist_grade", "show_grid"): False,
    }
    assert next(c for c in p.changes if c["param"] == "bins_rule")["implied"] is True


def test_flagship_logistic_command(wf):
    p = _parse(wf, "test size 25%, seed 123, balanced classes", "logit")
    assert _changes(p) == {
        ("logit", "mode"): "predict",
        ("logit", "test_size"): 0.25,
        ("logit", "seed"): 123,
        ("logit", "class_weight"): "balanced",
    }


def test_french_and_arabic_commands(wf):
    p = _parse(wf, "taille du test 25 %, graine 123, classes équilibrées", "logit")
    assert _changes(p)[("logit", "class_weight")] == "balanced"
    assert _changes(p)[("logit", "test_size")] == 0.25
    p = _parse(wf, "30 intervalles, couleur bleu foncé, sans grille", "hist_grade")
    assert _changes(p)[("hist_grade", "show_grid")] is False
    assert _changes(p)[("hist_grade", "fill_color")] == COLOURS["bleu fonce"]
    assert _changes(_parse(wf, "بدون شبكة", "hist_age")) == {("hist_age", "show_grid"): False}


def test_values_units_and_quotes(wf):
    assert _changes(_parse(wf, "confidence level 99%", "ttest")) == {("ttest", "confidence"): 0.99}
    # a setting limited to 0–1 without a declared unit still reads 90 % as 0.9
    assert _changes(_parse(wf, "confidence 90%", "corr")) == {("corr", "confidence"): 0.9}
    assert _changes(_parse(wf, "test size a quarter", "logit"))[("logit", "test_size")] == 0.25
    title = _changes(_parse(wf, 'title "Grades, 2026"', "hist_grade"))
    assert title == {("hist_grade", "title"): "Grades, 2026"}
    assert _changes(_parse(wf, "colour #AA3377", "hist_grade")) == {("hist_grade", "fill_color"): "#aa3377"}
    assert _changes(_parse(wf, "use z-scores with a threshold of 3", "outliers")) == {
        ("outliers", "k"): 3,
        ("outliers", "method"): "zscore",
    }


def test_parser_declines_rather_than_guessing(wf):
    # numbers left over: "5-fold … repeated 3 times" is not a simple command
    assert not _parse(wf, "use 5-fold cross-validation repeated 3 times", "logit").complete
    assert not _parse(wf, "replace missing values with 0", "missing").complete
    p = _parse(wf, "bins 30, make it pretty", "hist_grade")
    assert not p.complete and p.unparsed == ["make it pretty"]
    # a word used as one setting's value is not reused for another setting
    penalty = _changes(_parse(wf, "penalty none", "logit"))
    assert penalty == {("logit", "mode"): "predict", ("logit", "penalty"): "none"}


# ---------------------------------------------------------------- validation
def test_change_set_impacts_and_downstream(executor, wf):
    v = ChangeSetValidator(executor)
    res = v.validate(wf, {"changes": [{"node_id": "hist_grade", "param": "fill_color", "to": "#000000"}]})
    assert res["valid"] and res["impact"] == "cosmetic" and res["downstream"] == []
    res = v.validate(wf, {"changes": [{"node_id": "ttest", "param": "variant", "to": "student"}]})
    assert res["impact"] == "analytical"
    res = v.validate(wf, {"changes": [{"node_id": "missing", "param": "strategy", "to": "drop_rows"}]})
    assert res["impact"] == "data"
    assert "outliers" in res["downstream"] and "ttest" in res["downstream"]
    summary = res["summary"]["missing"]
    assert summary["rows_after"] <= summary["rows_before"]
    assert summary["cols_after"] == summary["cols_before"]
    res = v.validate(wf, {"changes": [{"op": "remove_node", "node_id": "bar"}]})
    assert res["valid"] and res["impact"] == "structural"
    # the highest impact wins
    res = v.validate(
        wf,
        {
            "changes": [
                {"node_id": "hist_grade", "param": "title", "to": "T"},
                {"node_id": "ttest", "param": "confidence", "to": 0.9},
            ]
        },
    )
    assert res["impact"] == "analytical"


def test_change_set_refusals(executor, wf):
    v = ChangeSetValidator(executor)

    def codes(changes, allowed=None):
        return [i["code"] for i in v.validate(wf, {"changes": changes}, allowed)["issues"]]

    assert codes([]) == ["empty"]
    assert codes([{"node_id": "ghost", "param": "x", "to": 1}]) == ["unknown_node"]
    assert codes([{"node_id": "ttest", "param": "bins", "to": 1}]) == ["unknown_param"]
    assert codes([{"node_id": "hist_grade", "param": "bins", "to": "lots"}]) == ["type"]
    assert codes([{"node_id": "ttest", "param": "confidence", "to": 3}]) == ["invalid"]
    # proposed against an older state of the node
    assert codes([{"node_id": "ttest", "param": "variant", "from": "student", "to": "welch"}]) == ["stale"]
    # never touches nodes the user did not refer to
    assert codes([{"node_id": "hist_age", "param": "title", "to": "x"}], {"hist_grade"}) == ["not_referenced"]
    assert codes([{"op": "connect", "source": "bar", "source_port": "chart", "target": "ttest",
                   "target_port": "table"}]) == ["structural"]  # fmt: skip


def test_validation_does_not_blame_existing_problems(executor, wf):
    wf = copy.deepcopy(wf)
    next(n for n in wf["nodes"] if n["id"] == "ttest")["params"]["confidence"] = 7  # already invalid
    res = ChangeSetValidator(executor).validate(
        wf, {"changes": [{"node_id": "ttest", "param": "variant", "to": "student"}]}
    )
    assert res["valid"]


# ---------------------------------------------------------------- assistant turns
def _turn(executor, wf, text, provider=None, **kw):
    s = GuideSession(REG, executor, copy.deepcopy(wf))
    return run_turn(s, text, provider, "en", **kw).to_dict()


def test_parser_answers_without_a_model(executor, wf):
    out = _turn(executor, wf, "@hist_grade bins 30, colour dark blue, no grid")
    cs = out["change_set"]
    assert cs["valid"] and cs["actor"] == "parser" and cs["impact"] == "cosmetic"
    assert out["mode"] == "parser"
    # the same colour could go to the other histogram: offered, never applied
    assert cs["extend"]["nodes"] == ["hist_age"]
    assert out["workflow"] == wf or out["workflow"]["nodes"] == wf["nodes"]


def test_ambiguity_asks_with_choices(executor, wf):
    out = _turn(executor, wf, "make the histogram red")
    assert out["change_set"] is None
    assert {c["id"] for c in out["clarify"]["choices"]} == {"hist_grade", "hist_age"}
    assert "?" in out["message"]


def test_selected_node_is_the_target(executor, wf):
    out = _turn(executor, wf, "bins 12", context_node="hist_age")
    assert [(c["node_id"], c["param"], c["to"]) for c in out["change_set"]["changes"]][-1] == (
        "hist_age",
        "bins",
        12,
    )
    # a question is not a command
    assert _turn(executor, wf, "what are bins?", context_node="hist_age").get("change_set") is None


def test_removal_and_unknown_settings(executor, wf):
    out = _turn(executor, wf, "remove @bar")
    assert out["change_set"]["changes"] == [
        {"op": "remove_node", "node_id": "bar", "impact": "structural", "ok": True}
    ]
    out = _turn(executor, wf, "@ttest colour blue")
    assert out["change_set"] is None and "did not understand" in out["message"]


def test_slash_commands(executor, wf):
    assert _turn(executor, wf, "/undo")["command"] == "undo"
    assert _turn(executor, wf, "/report")["command"] == "report"
    described = _turn(executor, wf, "/describe-data")["message"]
    assert "300 rows" in described
    checks = _turn(executor, wf, "/check-assumptions @ttest")["message"]
    assert checks.count("\n") >= 1
    explained = _turn(executor, wf, "#ttest")["message"]
    assert explained and _turn(executor, wf, "#ttest")["change_set"] is None
    nxt = _turn(executor, wf, "/suggest-next")["message"]
    assert nxt.startswith("Possible next steps") or nxt.startswith("Nothing to add")


def test_fix_issues_resets_invalid_settings(executor, wf):
    wf = copy.deepcopy(wf)
    next(n for n in wf["nodes"] if n["id"] == "ttest")["params"]["confidence"] = 7
    out = _turn(executor, wf, "/fix-issues")
    assert [(c["node_id"], c["param"], c["to"]) for c in out["change_set"]["changes"]] == [
        ("ttest", "confidence", 0.95)
    ]


class Script:
    name = "script"
    model = "test"
    leaves_machine = False

    def __init__(self, steps: list[Reply]) -> None:
        self.steps = steps
        self.sent: list[str] = []

    def chat(self, system, messages, tools, **_kw):
        self.sent.append(system + json.dumps(messages, default=str))
        if not self.steps:
            raise ProviderError("out of script")
        return self.steps.pop(0)


def _call(name: str, args: dict[str, Any], i: int = 0) -> dict[str, Any]:
    return {"id": f"c{i}", "name": name, "args": args}


def test_model_proposes_through_change_sets(executor, wf):
    p = Script(
        [
            Reply("", [_call("get_node", {"node_id": "hist_grade"})]),
            # first try touches a node the user did not mention: refused and told why
            Reply(
                "",
                [
                    _call(
                        "propose_changes",
                        {"changes": [{"node_id": "hist_age", "param": "show_grid", "to": False}]},
                        1,
                    )
                ],
            ),
            Reply(
                "",
                [
                    _call(
                        "propose_changes",
                        {
                            "intent": "more professional",
                            "changes": [
                                {"node_id": "hist_grade", "param": "fill_color", "to": "#1f3a93"},
                                {"node_id": "hist_grade", "param": "show_grid", "to": False},
                            ],
                            "explanation": "Dark blue bars, no grid.",
                        },
                        2,
                    )
                ],
            ),
            Reply("Dark blue bars and no grid; press Apply to keep it."),
        ]
    )
    out = _turn(executor, wf, "make @hist_grade look more professional", p)
    cs = out["change_set"]
    assert cs["actor"] == "ai" and cs["valid"]
    assert {c["param"] for c in cs["changes"]} == {"fill_color", "show_grid"}
    assert "not_referenced" in p.sent[2]  # the refusal reached the model
    assert "hist_grade (viz.histogram)" in p.sent[0]  # referenced nodes are named in the system prompt
    assert out["workflow"]["nodes"] == wf["nodes"]  # nothing applied


def test_model_cannot_set_parameters_on_canvas_nodes(executor, wf):
    s = GuideSession(REG, executor, copy.deepcopy(wf))
    res = s.call("set_parameters", {"node_id": "ttest", "params": {"variant": "student"}})
    assert "propose_changes" in res["error"]
    info = s.call("get_node", {"node_id": "logit"})
    test_size = next(x for x in info["settings"] if x["param"] == "test_size")
    assert test_size["unit"] == "fraction" and test_size["impact"] == "analytical"
    assert {c["name"] for c in info["columns"]["table"]} >= {"study_hours", "on_campus"}
    assert {n["id"] for n in s.call("get_workflow", {})["nodes"]} == {n["id"] for n in wf["nodes"]}


def test_parser_fast_path_skips_the_model(executor, wf):
    p = Script([])  # any call would fail
    out = _turn(executor, wf, "@logit test size 25%, seed 123, balanced classes", p)
    assert out["change_set"]["actor"] == "parser" and not p.sent
    # with the fast path off (evaluation), the model is asked
    out = _turn(executor, wf, "@logit seed 7", Script([Reply("I cannot.")]), use_parser=False)
    assert out["change_set"] is None


def test_model_failure_on_an_edit_explains_instead_of_planning(executor, wf):
    out = _turn(executor, wf, "@hist_grade make it pretty", Script([]))
    assert out["change_set"] is None and out["actions"] == []
    assert "did not understand" in out["message"]


# ---------------------------------------------------------------- API
def test_change_set_api(wf):
    client = TestClient(create_app())
    res = client.post(
        "/api/changes/validate",
        json={
            "workflow": wf,
            "change_set": {"changes": [{"node_id": "hist_grade", "param": "bins", "to": "25"}]},
            "allowed_nodes": ["hist_grade"],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["valid"] and body["changes"][0]["to"] == 25 and "workflow" not in body
    res = client.post(
        "/api/changes/validate",
        json={
            "workflow": wf,
            "change_set": {"changes": [{"node_id": "hist_age", "param": "bins", "to": 25}]},
            "allowed_nodes": ["hist_grade"],
        },
    )
    assert not res.json()["valid"]
    ask = client.post(
        "/api/guide/ask", json={"workflow": wf, "question": "@hist_grade no grid", "provider": "off"}
    ).json()
    assert ask["change_set"]["changes"][0]["to"] is False


def test_validator_adds_implied_mode_changes_for_any_proposer(executor, wf):
    res = ChangeSetValidator(executor).validate(
        wf, {"changes": [{"node_id": "hist_grade", "param": "bins", "to": 30}]}
    )
    implied = [c for c in res["changes"] if c.get("implied")]
    assert [(c["param"], c["to"]) for c in implied] == [("bins_rule", "count")]
    assert res["valid"] and res["changes"][0]["param"] == "bins"  # proposed changes keep their index


def test_model_values_written_as_words_are_accepted(executor, wf):
    res = ChangeSetValidator(executor).validate(
        wf,
        {
            "changes": [
                {"node_id": "hist_grade", "param": "fill_color", "to": "darkblue"},
                {"node_id": "hist_age", "param": "bins_rule", "to": "Sturges"},
            ]
        },
    )
    assert res["valid"]
    assert [c["to"] for c in res["changes"]] == ["#1f3a93", "sturges"]


def test_propose_changes_maps_a_node_type_to_the_one_referenced_node(executor, wf):
    session = GuideSession(get_registry(), executor, wf)
    session.allowed_nodes = {"missing"}
    out = session.tool_propose_changes([{"node_id": "prep.missing_values", "param": "value", "to": "0"}])
    assert out["status"] == "proposed" and out["changes"][0]["node_id"] == "missing"
    session.allowed_nodes = {"hist_grade", "hist_age"}  # two of that type: never guessed
    out = session.tool_propose_changes([{"node_id": "viz.histogram", "param": "bins", "to": 12}])
    assert out["status"] == "invalid"
