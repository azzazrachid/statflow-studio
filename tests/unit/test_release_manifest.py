"""The updater manifest attached to each release (scripts/release/post_release.py, ADR 0022)."""

from __future__ import annotations

import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _module():
    spec = importlib.util.spec_from_file_location("post_release", ROOT / "scripts/release/post_release.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_manifest_points_to_the_signed_setup_of_this_tag():
    mod = _module()
    m = mod.updater_manifest("0.4.0", "v0.4.0", "c2ln\n", "notes", datetime(2027, 1, 2, 3, 4, 5, tzinfo=UTC))
    assert m["version"] == "0.4.0" and m["pub_date"] == "2027-01-02T03:04:05Z"
    entry = m["platforms"]["windows-x86_64"]
    assert entry == m["platforms"]["windows-x86_64-nsis"]
    assert entry["signature"] == "c2ln"
    assert entry["url"].endswith("/releases/download/v0.4.0/StatFlow-Studio_0.4.0_x64-setup.exe")


def test_app_reads_the_manifest_of_the_latest_release_with_the_matching_key():
    conf = json.loads((ROOT / "apps/desktop/src-tauri/tauri.conf.json").read_text(encoding="utf-8"))
    up = conf["plugins"]["updater"]
    assert up["endpoints"] == [f"{_module().REPO_URL}/releases/latest/download/latest.json"]
    assert conf["bundle"]["createUpdaterArtifacts"] is True and len(up["pubkey"]) > 40
    caps = json.loads((ROOT / "apps/desktop/src-tauri/capabilities/default.json").read_text(encoding="utf-8"))
    assert "updater:default" in caps["permissions"]


def test_stage_builds_are_pre_releases_with_stage_titles():
    mod = _module()
    assert mod.stage_of("0.5.0-1") == 1 and mod.stage_of("0.4.0") is None and mod.stage_of("1.0.0") is None
    assert mod.title("v0.5.0-1", "0.5.0-1") == "StatFlow Studio v0.5.0-1 (Preview — Stage 1)"
    assert mod.title("v0.4.0", "0.4.0") == "StatFlow Studio v0.4.0 (Preview — Phase 3)"
    text = mod.banner("0.5.0-1")
    assert "Pre-release — Stage 1" in text and "stay on the latest regular" in text
