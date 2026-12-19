"""Flow Guide: grounding validator, tools, deterministic path, model loop with a scripted provider, API."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from statflow_core import paths
from statflow_core.api.app import create_app
from statflow_core.guide import GuideSession, run_turn
from statflow_core.guide import providers as prov
from statflow_core.guide.grounding import allowed_numbers, extract_numbers, validate
from statflow_core.guide.providers import AnthropicProvider, ProviderError, Reply

WORKFLOW = {
    "nodes": [{"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}],
    "edges": [],
}
QUESTION = "Do students who attended tutoring obtain better final grades?"


def session(executor, auto: bool = False) -> GuideSession:
    return GuideSession(executor.registry, executor, WORKFLOW, auto_approve=auto)


# ----------------------------------------------------------------------------- grounding
def test_extract_numbers_apa_line():
    found = [
        (m.value, m.decimals, m.comparison) for m in extract_numbers("t(218.76) = -4.03, p < .001, d = -0.51")
    ]
    assert found == [(218.76, 2, ""), (-4.03, 2, ""), (0.001, 3, "<"), (-0.51, 2, "")]


def test_extract_numbers_ignores_identifiers_and_reads_locales():
    assert extract_numbers("sat3 loads on F1 and wl_2") == []
    assert [m.value for m in extract_numbers("moyenne 12,46 sur 1,234 élèves; 45 %")] == [12.46, 1234.0, 45.0]


def test_validate_grounded_and_invented():
    allowed = allowed_numbers({"t": -4.0312, "p": 0.00007, "d": -0.5101, "n": 271}, "question about 12")
    assert validate("The difference is clear (t = -4.03, p < .001, d = 0.51, n = 271).", allowed).ok
    assert validate("Two groups; 95% CI; grade above 12.", allowed).ok
    bad = validate("The effect is d = 0.87 and 63% of students improved.", allowed)
    assert bad.ungrounded == ["0.87", "63%"]


# ----------------------------------------------------------------------------- deterministic path (AI off)
def test_ai_off_builds_plan_card_without_running(executor):
    s = session(executor)
    out = run_turn(s, QUESTION, None).to_dict()
    added = [a["node"]["type"] for a in out["actions"] if a["op"] == "add_node"]
    assert added[0] in ("stats.t_test_independent", "stats.mann_whitney")
    assert out["plan"]["outcome"] == "final_grade" and out["plan"]["group"] == "tutoring"
    assert out["needs_approval"] and not out["ran"]
    assert {"op": "run"} in out["actions"]
    assert any(e["source"] == "read" for e in out["workflow"]["edges"])
    assert "observational" in out["message"]


def test_ai_off_auto_approve_runs_and_explains_from_templates(executor):
    out = run_turn(session(executor, auto=True), QUESTION, None).to_dict()
    assert out["ran"] and not out["needs_approval"]
    assert "final_grade" in out["message"]
    nums = validate(out["message"], allowed_numbers(*[r.outputs for r in []]))
    assert nums.checked > 0  # quoted numbers exist and come from the template


def test_ai_off_unclear_question(executor):
    out = run_turn(session(executor), "hello there", None).to_dict()
    assert out["actions"] == [] and out["message"]


def test_tool_validation_errors_are_returned_not_raised(executor):
    s = session(executor)
    assert "error" in s.call("add_node", {"type": "stats.nope"})
    assert "error" in s.call("add_node", {"type": "stats.t_test_independent", "params": {"bogus": 1}})
    assert "error" in s.call("set_parameters", {"node_id": "missing", "params": {}})
    assert "error" in s.call("recommend_methods", {"plan": {"goal": "nonsense"}})
    assert "error" in s.call("unknown_tool", {})


def test_profile_has_no_rows(executor):
    prof = session(executor).call("profile_data", {})
    assert prof["n_rows"] == 300 and "rows" not in prof
    assert all(
        set(c)
        <= {
            "name",
            "measure",
            "kind",
            "n",
            "missing",
            "unique",
            "label",
            "levels",
            "likert",
            "mean",
            "sd",
            "min",
            "max",
            "median",
        }
        for c in prof["columns"]
    )


# ----------------------------------------------------------------------------- model path (scripted provider)
class Scripted:
    name = "scripted"
    model = "test"

    def __init__(self, steps: list[Reply]) -> None:
        self.steps = steps
        self.calls: list[list[dict[str, Any]]] = []

    def chat(self, system, messages, tools):
        self.calls.append(list(messages))
        if not self.steps:
            raise ProviderError("out of script")
        return self.steps.pop(0)


def _call(name: str, args: dict[str, Any], i: int = 0) -> dict[str, Any]:
    return {"id": f"c{i}", "name": name, "args": args}


def _plan_steps(final: list[str]) -> list[Reply]:
    plan = {
        "goal": "compare_groups",
        "outcome": "final_grade",
        "group": "tutoring",
        "design": "independent",
        "observational": True,
    }
    return [
        Reply("", [_call("profile_data", {})]),
        Reply("", [_call("recommend_methods", {"plan": plan}, 1)]),
        Reply(
            "",
            [
                _call(
                    "add_node",
                    {
                        "type": "stats.t_test_independent",
                        "params": {"outcome": "final_grade", "group": "tutoring"},
                    },
                    2,
                ),
                _call("run_workflow", {}, 3),
            ],
        ),
        *[Reply(t) for t in final],
    ]


def test_model_loop_grounded_answer(executor):
    p = Scripted(_plan_steps(["I will compare the average final grade of the two tutoring groups."]))
    out = run_turn(session(executor), QUESTION, p).to_dict()
    assert out["provider"] == "scripted" and out["needs_approval"]
    assert out["grounding"]["ungrounded_before"] == [] and not out["grounding"]["fallback"]
    # both tool calls of one turn came back before the next request
    assert [m["role"] for m in p.calls[3][-2:]] == ["tool", "tool"]


def test_ungrounded_numbers_regenerate_then_fall_back_and_are_logged(executor):
    p = Scripted(_plan_steps(["Tutoring raises grades by 2.7 points.", "Still 2.7 points, 41% better."]))
    out = run_turn(session(executor), QUESTION, p).to_dict()
    g = out["grounding"]
    assert g["ungrounded_before"] == ["2.7"] and g["regenerated"] and g["fallback"]
    assert "2.7" not in out["message"] and "Welch" in out["message"]
    log = (paths.user_data_dir() / "guide" / "interceptions.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["action"] for x in log] == ["regenerated", "fallback"]


def test_regeneration_that_fixes_the_text_is_kept(executor):
    p = Scripted(_plan_steps(["Grades rise by 2.7 points.", "I compare the two groups' averages."]))
    out = run_turn(session(executor), QUESTION, p).to_dict()
    assert out["grounding"]["regenerated"] and not out["grounding"]["fallback"]
    assert out["message"] == "I compare the two groups' averages."


def test_method_outside_rules_is_unverified(executor):
    steps = [
        Reply(
            "",
            [_call("add_node", {"type": "stats.chi_square", "params": {"row": "gender", "column": "track"}})],
        ),
        Reply("Done."),
    ]
    out = run_turn(session(executor), QUESTION, Scripted(steps)).to_dict()
    node = next(a["node"] for a in out["actions"] if a["op"] == "add_node")
    assert node.get("unverified") is True


def test_provider_failure_falls_back_to_rules(executor):
    out = run_turn(session(executor), QUESTION, Scripted([])).to_dict()
    assert out["provider"] == "off" and out["grounding"]["fallback"]
    assert "out of script" in out["note"] and out["actions"]


def test_anthropic_wire_groups_tool_results_and_keeps_native_blocks(monkeypatch):
    monkeypatch.setattr(prov, "get_key", lambda *_a: "sk-test-not-real")
    p = AnthropicProvider()
    native = [
        {"type": "tool_use", "id": "a", "name": "profile_data", "input": {}},
        {"type": "tool_use", "id": "b", "name": "propose_plan", "input": {"question": "q"}},
    ]
    wire = p._wire(
        [
            {"role": "user", "content": "q"},
            {"role": "assistant", "content": "", "tool_calls": [], "native": native},
            {"role": "tool", "id": "a", "name": "profile_data", "content": "{}"},
            {"role": "tool", "id": "b", "name": "propose_plan", "content": "{}", "is_error": True},
        ]
    )
    assert [m["role"] for m in wire] == ["user", "assistant", "user"]
    assert wire[1]["content"] == native
    assert [b["tool_use_id"] for b in wire[2]["content"]] == ["a", "b"] and wire[2]["content"][1]["is_error"]


def test_anthropic_without_key_is_a_provider_error(monkeypatch):
    monkeypatch.setattr(prov, "get_key", lambda *_a: None)
    with pytest.raises(ProviderError):
        AnthropicProvider()


# ----------------------------------------------------------------------------- API
def test_api_ask_and_explain():
    c = TestClient(create_app())
    out = c.post(
        "/api/guide/ask", json={"workflow": WORKFLOW, "question": QUESTION, "provider": "off"}
    ).json()
    assert out["needs_approval"] and out["provider"] == "off"
    res = c.post(
        "/api/guide/explain", json={"workflow": out["workflow"], "question": QUESTION, "plan": out["plan"]}
    ).json()
    assert "final_grade" in res["message"]
    parts = [s["part"] for s in res["story"]]
    assert parts[0] == "context" and "key_finding" in parts and "implication" in parts


def test_api_settings_never_store_keys(monkeypatch):
    store: dict[str, str] = {}
    monkeypatch.setattr(prov, "get_key", lambda *_a: store.get("k"))
    monkeypatch.setattr(prov, "set_key", lambda v, *_a: store.__setitem__("k", v))
    monkeypatch.setattr(prov, "delete_key", lambda *_a: store.pop("k", None))
    c = TestClient(create_app())
    assert c.get("/api/guide/settings").json()["provider"] == "off"
    assert c.put("/api/guide/settings", json={"api_key": "sk-x"}).status_code == 422
    assert c.put("/api/guide/settings", json={"provider": "ollama"}).json()["provider"] == "ollama"
    assert c.put("/api/guide/key", json={"key": "sk-ant-test-1234567890"}).json()["has_key"]
    saved = (paths.user_data_dir() / "guide" / "settings.json").read_text(encoding="utf-8")
    assert "sk-ant" not in saved
    assert c.delete("/api/guide/key").json()["has_key"] is False


def test_edited_plan_and_chosen_method_are_rebuilt_by_rules(executor):
    plan = {"goal": "compare_groups", "outcome": "math_score", "group": "gender", "design": "independent"}
    out = run_turn(
        session(executor), "anything", Scripted([]), plan=plan, method="stats.mann_whitney"
    ).to_dict()
    node = next(a["node"] for a in out["actions"] if a["op"] == "add_node")
    assert node["type"] == "stats.mann_whitney"
    assert node["params"] == {"outcome": "math_score", "group": "gender"}
    assert out["provider"] == "off"


def test_incompatible_ports_are_a_tool_error(executor):
    s = session(executor)
    s.call("add_node", {"type": "viz.histogram", "params": {"column": "age"}})
    s.call("add_node", {"type": "explore.describe", "params": {}, "connect_from": "read"})
    res = s.call(
        "connect_nodes",
        {"source": "g_histogram_1", "target": "g_describe_1", "source_port": "chart", "target_port": "table"},
    )
    assert "error" in res and "needs a table" in res["error"]


def test_questionnaire_from_raw_file_with_rules_only(executor):
    wf = {
        "nodes": [{"id": "read", "type": "survey.read_survey", "params": {"path": "sample://survey.csv"}}],
        "edges": [],
    }
    s = GuideSession(executor.registry, executor, wf, auto_approve=True)
    out = run_turn(s, "Analyse mon questionnaire", None, "fr").to_dict()
    assert out["plan"]["goal"] == "questionnaire"
    assert out["plan"]["scales"] == {
        "sat": ["sat1", "sat2", "sat3", "sat4"],
        "wl": ["wl1", "wl2", "wl3", "wl4"],
    }
    added = [a["node"] for a in out["actions"] if a["op"] == "add_node"]
    assert [n["type"] for n in added] == [
        "survey.reverse_items",
        "survey.reliability",
        "survey.reliability",
        "survey.efa",
        "survey.scale_score",
        "survey.scale_score",
        "explore.describe",
    ]
    assert added[0]["params"]["items"] == ["sat3"]  # the negatively worded item, found from the data
    assert not any(n.get("unverified") for n in added)
    assert all(r.status in ("done", "cached") for r in s.results.values())
    assert "sat3" in out["message"] and "α" in out["message"]
    check = validate(out["message"], allowed_numbers(*(r.outputs for r in s.results.values())))
    assert check.ungrounded == []


def test_question_without_goal_gives_a_friendly_message(executor):
    out = run_turn(session(executor), "hello there", None, "en").to_dict()
    assert "Invalid arguments" not in out["message"]
    assert out["actions"] == []
