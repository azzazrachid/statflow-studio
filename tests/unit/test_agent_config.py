"""Multi-agent configuration (plan Stage 3): modes, presets, a model per role, estimates, auto setup."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from statflow_core.api.app import create_app
from statflow_core.guide import providers as prov
from statflow_core.guide import settings
from statflow_core.guide.agents import config as C
from statflow_core.guide.providers import Reply

WF = {
    "nodes": [{"id": "read", "type": "io.read_csv", "params": {"path": "sample://students.csv"}}],
    "edges": [],
}
Q = "Do students with tutoring get better final grades?"
GB = 1024**3
SUPPORT = {
    "stance": "support",
    "claim": "Welch's t-test fits.",
    "method": "welch_t",
    "evidence": ["kb:welch_t"],
    "confidence": 0.8,
}


class Fake:
    """Stands in for a local model: always supports Welch's t-test; counts calls."""

    name, leaves_machine = "ollama", False

    def __init__(self, model: str = "qwen2.5:3b") -> None:
        self.model, self.calls = model, 0

    def chat(self, system, messages, tools, **_kw):
        self.calls += 1
        time.sleep(0.02)  # measurable, so the speed record is really written
        return Reply(json.dumps(SUPPORT))


def base(**kw):
    return {**settings.DEFAULTS, "provider": "ollama", "ollama_model": "qwen2.5:3b", **kw}


# -- settings -------------------------------------------------------------------------------------------


def test_settings_validate_mode_preset_and_roles():
    out = settings.save(
        {
            "ai_mode": "multi",
            "agents_preset": "fast",
            "agent_models": {
                "critical_reviewer": {"provider": "anthropic", "model": "claude-haiku-5-5"},
                "methodologist": {"provider": "", "model": "x"},
            },
        }
    )
    assert out["agent_models"] == {
        "critical_reviewer": {"provider": "anthropic", "model": "claude-haiku-5-5"}
    }
    for bad in (
        {"ai_mode": "many"},
        {"agents_preset": "slow"},
        {"agent_models": {"moderator": {"provider": "ollama"}}},
        {"agent_models": {"methodologist": {"provider": "gpt"}}},
    ):
        with pytest.raises(ValueError):
            settings.save(bad)
    with pytest.raises(ValueError):  # keys never go into settings
        settings.save(
            {"agent_models": {"methodologist": {"provider": "openai", "model": "m"}}, "api_key": "x"}
        )


def test_mode_off_turns_every_model_off():
    assert prov.make_provider(base(ai_mode="off")) is None
    assert prov.make_provider(base(ai_mode="single")) is not None


# -- presets and roles -----------------------------------------------------------------------------------


def test_presets_choose_speaking_roles():
    assert C.plan_roles(base(ai_mode="single")) == {}
    assert set(C.plan_roles(base(ai_mode="multi", agents_preset="fast"))) == {
        "methodologist",
        "critical_reviewer",
    }
    assert set(C.plan_roles(base(ai_mode="multi", agents_preset="rigorous"))) == set(C.MODEL_ROLES)
    cfg = base(
        ai_mode="multi",
        agents_preset="balanced",
        agent_models={
            "data_analyst": {"provider": "off", "model": ""},
            "critical_reviewer": {"provider": "anthropic", "model": "claude-haiku-5-5"},
        },
    )
    roles = C.plan_roles(cfg)
    assert "data_analyst" not in roles  # rules only for that role
    assert roles["critical_reviewer"]["provider"] == "anthropic"
    assert roles["critical_reviewer"]["anthropic_model"] == "claude-haiku-5-5"
    assert roles["methodologist"]["max_tokens"] == 800


def test_providers_are_shared_by_roles_with_the_same_model(monkeypatch):
    made = []
    monkeypatch.setattr(
        prov, "make_provider", lambda s: made.append(C.model_key(s)) or Fake(s["ollama_model"])
    )
    out = C.build_providers(
        base(
            ai_mode="multi",
            agents_preset="balanced",
            agent_models={"critical_reviewer": {"provider": "ollama", "model": "qwen2.5:7b"}},
        )
    )
    assert made == ["ollama:qwen2.5:3b", "ollama:qwen2.5:7b"]
    assert out["methodologist"] is out["data_analyst"] and out["critical_reviewer"].model == "qwen2.5:7b"


# -- estimates -------------------------------------------------------------------------------------------


def test_estimate_defaults_then_measured_speed():
    cpu = {"ram": 8 * GB, "vram": None}
    e = C.estimate(base(ai_mode="multi", agents_preset="fast"), cpu, prompt_tokens=2000, flagged=False)
    # qwen2.5:3b on a CPU: 12 s per billion parameters = 36 s per call, 1 round, up to 1 retry
    assert [r["role"] for r in e["roles"]] == ["methodologist", "critical_reviewer"]
    assert e["roles"][0]["source"] == "default" and e["roles"][0]["seconds"] == 36.0
    assert (e["seconds_min"], e["seconds_max"], e["model_calls_max"]) == (72, 144, 4)
    assert e["tokens_in"] == 4000 and e["cost_usd"] == 0.0 and not e["leaves_machine"]
    C.record("ollama:qwen2.5:3b", 100.0, 4)  # 25 s per call measured on this PC
    C.record("ollama:qwen2.5:3b", 60.0, 2)  # mean of 25 and 30
    e = C.estimate(base(ai_mode="multi", agents_preset="fast"), cpu, prompt_tokens=2000, flagged=False)
    assert e["roles"][0] == {
        "role": "methodologist",
        "model": "ollama:qwen2.5:3b",
        "local": True,
        "seconds": 27.5,
        "source": "measured",
        "runs": 2,
    }
    assert C.estimate(base(ai_mode="single"), cpu, 2000, False)["model_calls_max"] == 0


def test_estimate_cost_from_published_prices_only():
    cfg = base(
        ai_mode="multi", agents_preset="fast", provider="anthropic", anthropic_model="claude-haiku-5-5"
    )
    e = C.estimate(cfg, {"ram": 8 * GB}, prompt_tokens=10_000, flagged=False)
    # 2 roles x 1 round: 20,000 input at $0.10/M + 700 output at $0.50/M
    assert e["cost_usd"] == round(20_000 * 0.10 / 1e6 + 700 * 0.50 / 1e6, 4) and e["leaves_machine"]
    unknown = base(
        ai_mode="multi",
        agents_preset="fast",
        provider="opencode",
        opencode_model="opencode/deepseek-v4.1-flash-free",
    )
    e_unknown = C.estimate(unknown, {"ram": 8 * GB}, 10_000, False)
    assert e_unknown["cost_usd"] is None and e_unknown["leaves_machine"]
    local_opencode = C.estimate(
        base(ai_mode="multi", agents_preset="fast", provider="opencode", opencode_model="ollama/qwen2.5:3b"),
        {"ram": 8 * GB},
        10_000,
        False,
    )
    assert local_opencode["cost_usd"] == 0.0 and not local_opencode["leaves_machine"]
    econ = C.estimate(base(ai_mode="multi", agents_preset="balanced"), {"ram": 8 * GB}, 1000, flagged=True)
    assert "econometrician" in [r["role"] for r in econ["roles"]]


# -- auto setup ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("hw", "pref", "keys", "rec", "want"),
    [
        ({"ram": 8 * GB}, "balanced", {"opencode": True}, "qwen2.5:3b", ("multi", "balanced", "opencode")),
        ({"ram": 8 * GB}, "quality", {"opencode": True}, None, ("multi", "rigorous", "opencode")),
        ({"ram": 8 * GB}, "private", {"opencode": True}, "qwen2.5:3b", ("single", "fast", "ollama")),
        ({"ram": 32 * GB, "vram": 12 * GB}, "private", {}, "qwen2.5:14b", ("multi", "balanced", "ollama")),
        ({"ram": 4 * GB}, "private", {}, None, ("off", "fast", "off")),
    ],
)
def test_auto_setup(hw, pref, keys, rec, want):
    out = C.auto_setup(hw, pref, has_keys=keys, recommended=rec)
    assert (out["ai_mode"], out["agents_preset"], out["provider"]) == want


def test_auto_setup_low_ram_cpu_suggests_cloud_but_never_chooses_it():
    out = C.auto_setup({"ram": 8 * GB}, "balanced", has_keys={}, recommended="qwen2.5:3b")
    assert out["provider"] == "ollama" and out["suggest_cloud"] and "low_ram" in out["reasons"]


# -- API -------------------------------------------------------------------------------------------------


def test_debate_follows_the_saved_mode_and_records_speed(monkeypatch):
    c = TestClient(create_app(token=""))
    fake = Fake()
    monkeypatch.setattr(prov, "make_provider", lambda s: fake if s.get("provider") == "ollama" else None)
    settings.save({"provider": "ollama", "ollama_model": "qwen2.5:3b", "ai_mode": "single"})
    body = {"workflow": WF, "question": Q}
    single = c.post("/api/agents/recommend", json=body).json()
    assert single["mode"] == "rules" and single["mode_note"] == "multi_off" and fake.calls == 0
    settings.save({"ai_mode": "multi", "agents_preset": "fast"})
    multi = c.post("/api/agents/recommend", json=body).json()
    assert multi["mode"] == "model" and multi["mode_note"] is None
    assert set(multi["agents"]) == {"methodologist", "critical_reviewer"} and fake.calls == 2
    stats = C.load_stats()["ollama:qwen2.5:3b"]
    assert stats["runs"] == 1 and stats["per_call"] >= 0.02  # one measurement per debate, not per agent
    settings.save({"ai_mode": "off"})
    assert c.post("/api/agents/recommend", json=body).json()["mode_note"] == "ai_off"


def test_estimate_endpoint_measures_the_prompt():
    c = TestClient(create_app(token=""))
    settings.save(
        {"provider": "ollama", "ollama_model": "qwen2.5:3b", "ai_mode": "multi", "agents_preset": "fast"}
    )
    out = c.post("/api/agents/estimate", json={"workflow": WF, "question": Q}).json()
    assert out["measured_prompt"] and out["prompt_tokens"] > 900 and out["model_calls_max"] == 4
    unsaved = c.post(
        "/api/agents/estimate",
        json={"workflow": WF, "question": Q, "settings": {"agents_preset": "rigorous"}},
    ).json()
    assert unsaved["rounds"] == 3
    assert settings.load()["agents_preset"] == "fast"  # nothing saved


def test_auto_setup_endpoint_saves_nothing(monkeypatch):
    from statflow_core.guide import hardware

    monkeypatch.setattr(
        hardware,
        "recommendations",
        lambda url, online=True: {
            "hardware": {"ram": 8 * GB, "vram": None},
            "recommended": "qwen2.5:3b",
            "ollama_running": True,
        },
    )
    monkeypatch.setattr(prov, "get_key", lambda k="anthropic": None)
    c = TestClient(create_app(token=""))
    before = settings.load()
    out = c.post("/api/agents/auto-setup", json={"preference": "balanced"}).json()
    assert out["ai_mode"] == "single" and out["coding_agent"] == "opencode/deepseek-v4.1-flash-free"
    assert (
        c.post("/api/agents/auto-setup", json={"preference": "private"}).json()["coding_agent"]
        == "ollama/qwen2.5:3b"
    )
    assert settings.load() == before


# -- OpenCode provider (fake ACP server, as in test_workspace) -------------------------------------------


def test_opencode_provider_answers_over_acp_and_refuses_every_tool(tmp_path):
    from statflow_core.guide.opencode import OpenCodeProvider

    fake = Path(__file__).parent / "fixtures" / "fake_acp.py"
    p = OpenCodeProvider("ollama/qwen2.5:7b", command=[sys.executable, str(fake)], folder=tmp_path)
    try:
        reply = p.chat("You are a helper.", [{"role": "user", "content": "Write notes"}], [])
        assert "Writing notes.py" in reply.text
        assert (tmp_path / "chosen.txt").read_text().strip() == "no"  # the permission was refused
        assert p.capabilities()["tools"] is False  # ACP carries text only: the Guide uses its JSON mode
        assert p.leaves_machine is False  # an ollama/ model stays on this PC
    finally:
        p.stop()


def test_opencode_provider_labels_hosted_models_and_reports_a_missing_exe(tmp_path, monkeypatch):
    from statflow_core.guide import opencode

    assert opencode.OpenCodeProvider("opencode/deepseek-v4.1-flash-free").leaves_machine
    monkeypatch.setattr(opencode, "find_opencode", lambda path="": {"found": False})
    p = opencode.OpenCodeProvider("ollama/qwen2.5:7b", folder=tmp_path)
    with pytest.raises(Exception, match="OpenCode was not found"):
        p.chat("s", [{"role": "user", "content": "x"}], [])
