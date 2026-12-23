"""Study Mode texts in English, French and Arabic (Appendix F), loaded from ``i18n/`` next to this file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

LANGUAGES = ("en", "fr", "ar")


def i18n_dir() -> Path:
    return Path(__file__).resolve().parent / "i18n"


@lru_cache(maxsize=8)
def _cached(lang: str, mtime: float) -> dict[str, Any]:
    path = i18n_dir() / f"{lang}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a YAML mapping")
    return data


def texts(lang: str = "en") -> dict[str, Any]:
    lang = lang if lang in LANGUAGES else "en"
    path = i18n_dir() / f"{lang}.yaml"
    return _cached(lang, path.stat().st_mtime)


def task_text(task_id: str, set_: str, lang: str = "en") -> dict[str, str]:
    t = texts(lang)
    return {"title": t["tasks"][task_id]["title"], "brief": t["briefs"][f"{task_id}_{set_}"]}
