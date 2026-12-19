"""Node translations: ``<node dir>/i18n/<lang>.yaml`` next to ``node.yaml``.

A translation file may hold ``name``, ``help`` (summary, plain, when_to_use, when_not_to_use, example),
``inputs``/``outputs`` (port id → label), ``parameters`` (id → label, description, option_labels),
``constraints`` (messages, in manifest order) and
``interpretation_template`` (answer, explanation, technical — or one string). Anything missing falls back
to English. Translated templates use the same variables as the English ones (checked by the tests).
"""

from __future__ import annotations

import copy
import dataclasses
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from statflow_core.nodes.manifest import NodeManifest
from statflow_core.reports.interpret import render_interpretation

LANGUAGES = ("fr", "ar")


@lru_cache(maxsize=512)
def _load(directory: str, language: str) -> dict[str, Any]:
    path = Path(directory) / "i18n" / f"{language}.yaml"
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def translation(manifest: NodeManifest, language: str) -> dict[str, Any]:
    if language not in LANGUAGES:
        return {}
    return _load(str(manifest.directory), language)


def localized_manifest(manifest: NodeManifest, language: str) -> dict[str, Any]:
    """The manifest data with names, labels and help replaced where a translation exists."""
    tr = translation(manifest, language)
    data = copy.deepcopy(manifest.data)
    if not tr:
        return data
    if tr.get("name"):
        data["name"] = tr["name"]
    help_tr = tr.get("help") or {}
    data["help"] = {**data.get("help", {}), **{k: v for k, v in help_tr.items() if v}}
    for kind in ("inputs", "outputs"):
        labels = tr.get(kind) or {}
        for port in data.get(kind, []):
            if labels.get(port["id"]):
                port["label"] = labels[port["id"]]
    params_tr = tr.get("parameters") or {}
    for spec in data.get("parameters", []):
        p = params_tr.get(spec["id"]) or {}
        for key in ("label", "description"):
            if p.get(key):
                spec[key] = p[key]
        if p.get("option_labels"):
            spec["option_labels"] = {**(spec.get("option_labels") or {}), **p["option_labels"]}
    for rule, message in zip(data.get("constraints") or [], tr.get("constraints") or [], strict=False):
        if message:
            rule["message"] = message  # constraint messages are translated in manifest order
    if tr.get("interpretation_template"):
        data["interpretation_template"] = tr["interpretation_template"]
    return data


def _layers(template: Any) -> dict[str, str]:
    if isinstance(template, str):
        return {"answer": template}
    return dict(template or {})


def localize_result(result: Any, manifest: NodeManifest, language: str) -> Any:
    """A copy of a NodeResult whose sentences are rendered from the translated template.

    The cached result is never modified. Nodes without a translation, or results without the values
    the template was filled with, are returned unchanged.
    """
    from statflow_core.stats.report import Report

    tr = translation(manifest, language).get("interpretation_template")
    values = getattr(result, "template_values", None)
    if not tr or values is None or result.status not in ("done", "cached"):
        return result
    english = _layers(manifest.data.get("interpretation_template"))
    layers = {
        k: render_interpretation(v, values, language) for k, v in _layers(tr).items() if v and k in english
    }
    old_answer = result.info.get("interpretation")
    outputs = dict(result.outputs)
    for port, value in outputs.items():
        if isinstance(value, Report):
            outputs[port] = dataclasses.replace(
                value,
                answer=layers.get("answer", value.answer),
                explanation=layers.get("explanation", value.explanation),
                technical=layers.get("technical", value.technical),
            )
        elif isinstance(value, str) and old_answer and value == old_answer and "answer" in layers:
            outputs[port] = layers["answer"]
    info = dict(result.info)
    if "answer" in layers and "interpretation" in info:
        info["interpretation"] = layers["answer"]
    return dataclasses.replace(result, outputs=outputs, info=info)
