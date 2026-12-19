"""Render interpretation templates (Jinja) with values coming only from executed node outputs."""

from __future__ import annotations

import math
import re
from contextvars import ContextVar
from typing import Any

from jinja2 import StrictUndefined
from jinja2.sandbox import SandboxedEnvironment

from statflow_core.stats import apa


def fmt_number(value: Any, digits: int = 2) -> str:
    """Display rounding used everywhere in the UI (and by the number-grounding validator later)."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if not math.isfinite(v):
        return "—"
    if v != 0 and abs(v) < 10 ** (-digits):
        return f"{v:.{digits}g}"
    return f"{v:.{digits}f}"


_env = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False, trim_blocks=True, lstrip_blocks=True)
_env.filters["fmt"] = fmt_number
_env.filters["num"] = apa.num
_env.filters["apa"] = apa.bounded
_env.filters["p"] = apa.p_value
_env.filters["df"] = apa.df_text
_env.filters["pct"] = lambda v, d=1: "—" if v is None else f"{float(v) * 100:.{d}f}%"
_language: ContextVar[str] = ContextVar("interpretation_language", default="en")

# words that nodes pass into templates as values (effect magnitudes, directions); translated templates
# write {{ magnitude | w }} so these are shown in the report's language
VOCABULARY: dict[str, dict[str, str]] = {
    "fr": {
        "negligible": "négligeable",
        "small": "faible",
        "medium": "moyenne",
        "large": "forte",
        "unknown": "inconnue",
        "positive": "positif",
        "negative": "négatif",
        "no": "aucun",
        "weak": "faible",
        "moderate": "modérée",
        "strong": "forte",
        "very strong": "très forte",
        "higher": "plus élevé",
        "lower": "plus bas",
        "increase": "augmente",
        "decrease": "diminue",
        "drop": "supprimées",
        "mean": "la moyenne",
        "median": "la médiane",
        "flag": "signalées",
        "cap": "plafonnées",
        "remove": "supprimées",
        "keep": "conservées",
        "fill": "remplacées",
        "excellent": "excellente",
        "good": "bonne",
        "acceptable": "acceptable",
        "questionable": "discutable",
        "poor": "faible",
        "unacceptable": "inacceptable",
        "adequate": "adéquate",
        "mediocre": "médiocre",
        "needs work": "à améliorer",
        "within each row": "dans chaque ligne",
        "within each column": "dans chaque colonne",
        "of the total": "sur le total",
    },
    "ar": {
        "negligible": "ضئيل",
        "small": "صغير",
        "medium": "متوسط",
        "large": "كبير",
        "unknown": "غير معروف",
        "positive": "طردي",
        "negative": "عكسي",
        "no": "لا",
        "weak": "ضعيف",
        "moderate": "متوسط",
        "strong": "قوي",
        "very strong": "قوي جداً",
        "higher": "أعلى",
        "lower": "أدنى",
        "increase": "يزداد",
        "decrease": "ينخفض",
        "drop": "حُذفت",
        "mean": "المتوسط",
        "median": "الوسيط",
        "flag": "عُلِّمت",
        "cap": "قُيِّدت",
        "remove": "حُذفت",
        "keep": "أُبقيت",
        "fill": "عُوِّضت",
        "excellent": "ممتاز",
        "good": "جيد",
        "acceptable": "مقبول",
        "questionable": "مشكوك فيه",
        "poor": "ضعيف",
        "unacceptable": "غير مقبول",
        "adequate": "كافٍ",
        "mediocre": "متواضع",
        "needs work": "تحتاج إلى تحسين",
        "within each row": "ضمن كل صف",
        "within each column": "ضمن كل عمود",
        "of the total": "من المجموع",
    },
}
CI_LABEL = {"en": "CI", "fr": "IC", "ar": "فترة الثقة"}


def _word(value: Any) -> str:
    text = str(value)
    return VOCABULARY.get(_language.get(), {}).get(text, text)


def _ci(low: Any, high: Any, digits: int = 2, level: float = 0.95) -> str:
    label = CI_LABEL.get(_language.get(), "CI")
    return f"{round(level * 100)}% {label} [{apa.num(low, digits)}, {apa.num(high, digits)}]"


_env.filters["w"] = _word
_env.globals["ci"] = _ci


def render_interpretation(template: str, values: dict[str, Any], language: str = "en") -> str:
    token = _language.set(language)
    try:
        text = _env.from_string(template).render(**values)
    finally:
        _language.reset(token)
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", text)).strip()
