"""OpenCode as the assistant's provider: health and model list from its ACP session (fake server)."""

from __future__ import annotations

import sys
from pathlib import Path

from statflow_core.guide.opencode import OpenCodeProvider

FAKE_ACP = Path(__file__).parent / "fixtures" / "fake_acp.py"


def _provider(folder: Path, model: str = "ollama/qwen2.5:7b") -> OpenCodeProvider:
    return OpenCodeProvider(model, command=[sys.executable, str(FAKE_ACP)], folder=folder, timeout=30)


def test_models_and_health_come_from_the_acp_session(odd_dir: Path):
    p = _provider(odd_dir)
    try:
        assert p.list_models() == [
            "ollama/qwen2.5:7b",
            "opencode/deepseek-v4.1-flash-free",
            "opencode/iceman-free",
        ]
        assert p.health()["status"] in ("connected", "slow")
        assert p.capabilities() == {"context_window": None, "tools": False, "structured": True}
        assert p.leaves_machine is False  # ollama/... is a local model
    finally:
        p.stop()


def test_a_model_opencode_does_not_offer_is_reported(odd_dir: Path):
    p = _provider(odd_dir, model="nope/model")
    try:
        assert p.health()["code"] == "model_missing"
    finally:
        p.stop()


def test_missing_opencode_is_offline(odd_dir: Path):
    p = OpenCodeProvider(command=[str(odd_dir / "no-opencode.exe")], folder=odd_dir)
    h = p.health()
    assert h["status"] == "offline" and h["detail"]


def test_an_old_opencode_is_refused_before_it_starts(odd_dir: Path, monkeypatch):
    monkeypatch.setattr(
        "statflow_core.guide.opencode.find_opencode",
        lambda path="": {"found": True, "path": "opencode", "version": "1.19.3", "supported": False},
    )
    p = OpenCodeProvider(folder=odd_dir)
    h = p.health()
    assert h["status"] == "offline" and "2.6" in h["detail"]
