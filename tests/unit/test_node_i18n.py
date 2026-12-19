"""Node translations (fr, ar): valid ids, the same template variables as English, and real renders."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
import pyreadstat
import pytest
from jinja2 import meta

from statflow_core.graph import Executor, OutputCache, Workflow
from statflow_core.nodes.i18n import LANGUAGES, localized_manifest, translation
from statflow_core.nodes.registry import get_registry
from statflow_core.paths import templates_dir
from statflow_core.reports.interpret import _env as ENV  # same filters as real rendering
from statflow_core.stats.report import Report

HELP_KEYS = {"summary", "plain", "when_to_use", "when_not_to_use", "example"}
TOP_KEYS = {"name", "inputs", "outputs", "parameters", "help", "interpretation_template", "constraints"}
MANIFESTS = get_registry().all()


def layers(template: Any) -> dict[str, str]:
    return {"answer": template} if isinstance(template, str) else dict(template or {})


def variables(text: str) -> set[str]:
    return meta.find_undeclared_variables(ENV.parse(text))


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("manifest", MANIFESTS, ids=lambda m: m.id)
def test_translation_is_complete_and_valid(manifest, language):
    tr = translation(manifest, language)
    assert tr, f"{manifest.id} has no {language} translation"
    assert set(tr) <= TOP_KEYS
    assert tr.get("name") and tr.get("help", {}).get("summary")
    assert set(tr.get("help", {})) <= HELP_KEYS
    for kind in ("inputs", "outputs"):
        assert set(tr.get(kind) or {}) <= {p["id"] for p in getattr(manifest, kind)}
    specs = {p["id"]: p for p in manifest.parameters}
    for pid, p in (tr.get("parameters") or {}).items():
        assert pid in specs, f"{manifest.id}: unknown parameter {pid}"
        assert set(p) <= {"label", "description", "option_labels"}
        assert set(p.get("option_labels") or {}) <= {str(o) for o in specs[pid].get("options", [])}
    # every visible parameter label is translated
    assert {pid for pid, s in specs.items() if s.get("label")} <= {
        pid for pid, p in (tr.get("parameters") or {}).items() if p.get("label")
    }
    # one translated message per constraint, in manifest order
    assert len(tr.get("constraints") or []) in (0, len(manifest.data.get("constraints") or []))
    english = layers(manifest.data.get("interpretation_template"))
    translated = layers(tr.get("interpretation_template"))
    assert set(translated) == set(english), f"{manifest.id}: template layers differ"
    for layer, text in translated.items():
        # same variables: a translation can neither drop nor invent a number
        assert variables(text) == variables(english[layer]), (manifest.id, layer)
    loc = localized_manifest(manifest, language)
    assert loc["id"] == manifest.id and loc["name"] == tr["name"]


def _fill(value: Any, folder: Path) -> Any:
    if isinstance(value, str):
        return value.replace("{dir}", folder.as_posix())
    if isinstance(value, list):
        return [_fill(v, folder) for v in value]
    if isinstance(value, dict):
        return {k: _fill(v, folder) for k, v in value.items()}
    return value


def _reader_files(folder: Path) -> None:
    """Small files for the readers the built-in templates do not use."""
    df = pd.DataFrame({"id": [1, 2, 3, 4], "when": ["2026-01-15", "2026-02-20", "2026-03-05", "2026-04-30"]})
    df["score"] = [12.5, 9.0, 15.25, 11.0]
    df.to_excel(folder / "notes élèves.xlsx", index=False)
    pd.DataFrame({"id": [1, 2, 3], "extra": ["a", "b", "c"]}).to_parquet(folder / "table.parquet")
    pyreadstat.write_sav(df[["id", "score"]], str(folder / "enquête.sav"))
    df[["id", "score"]].to_stata(folder / "données.dta", write_index=False)
    with sqlite3.connect(folder / "base.sqlite") as con:
        df.to_sql("t", con, index=False)
    con.close()


def _workflows(folder: Path) -> list[dict[str, Any]]:
    flows = [
        json.loads(p.read_text(encoding="utf-8"))["workflow"] for p in sorted(templates_dir().glob("*.sflow"))
    ]
    extra = Path(__file__).parent / "i18n_workflows.json"
    flows += _fill(json.loads(extra.read_text(encoding="utf-8")), folder)
    return [f for f in flows if f.get("nodes")]


@pytest.fixture(scope="module")
def rendered(tmp_path_factory) -> dict[str, dict[str, dict[str, str]]]:
    """node type → language → answer, from real runs of templates and extra workflows."""
    folder = tmp_path_factory.mktemp("i18n") / "Données étudiants بيانات"
    folder.mkdir()
    _reader_files(folder)
    ex = Executor(get_registry(), OutputCache())
    out: dict[str, dict[str, dict[str, str]]] = {}
    for wf in _workflows(folder):
        w = Workflow.model_validate(wf)
        types = {n.id: n.type for n in w.nodes}
        for lang in ("en", *LANGUAGES):
            for nid, res in ex.run(w, language=lang).items():
                if res.status not in ("done", "cached"):
                    continue
                rep = next((v for v in res.outputs.values() if isinstance(v, Report)), None)
                text = (rep.answer + " " + rep.explanation) if rep else res.info.get("interpretation", "")
                if text:
                    out.setdefault(types[nid], {}).setdefault(lang, {})[nid] = text
    return out


def test_every_translated_template_renders_from_a_real_run(rendered):
    with_template = [m.id for m in MANIFESTS if m.data.get("interpretation_template")]
    missing = [t for t in with_template if not all(lang in rendered.get(t, {}) for lang in LANGUAGES)]
    assert not missing, f"no run renders these nodes in every language: {missing}"
    for node_type, by_lang in rendered.items():
        for lang in LANGUAGES:
            for nid, text in by_lang.get(lang, {}).items():
                assert "{{" not in text and "{%" not in text
                assert text != by_lang["en"][nid], f"{node_type} ({lang}) still English: {text}"
