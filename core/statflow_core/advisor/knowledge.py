"""Load and validate the knowledge base in ``knowledge/`` (cached; reloaded when files change)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from statflow_core.paths import knowledge_dir

LANGUAGES = ("en", "fr", "ar")


def _read(name: str) -> dict[str, Any]:
    path = knowledge_dir() / name
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a YAML mapping")
    return data


@lru_cache(maxsize=8)
def _cached(name: str, mtime: float) -> dict[str, Any]:
    return _read(name)


def load(name: str) -> dict[str, Any]:
    path: Path = knowledge_dir() / name
    return _cached(name, path.stat().st_mtime)


def methods() -> list[dict[str, Any]]:
    return list(load("methods.yaml")["methods"])


def method(method_id: str) -> dict[str, Any]:
    for m in methods():
        if m["id"] == method_id:
            return m
    raise KeyError(method_id)


def goals() -> dict[str, dict[str, Any]]:
    return dict(load("methods.yaml")["goals"])


def assumptions() -> dict[str, dict[str, Any]]:
    return dict(load("assumptions.yaml")["assumptions"])


def pitfalls() -> dict[str, dict[str, Any]]:
    return dict(load("pitfalls.yaml")["pitfalls"])


def glossary(lang: str = "en") -> dict[str, dict[str, str]]:
    lang = lang if lang in LANGUAGES else "en"
    return dict(load(f"glossary.{lang}.yaml")["terms"])
