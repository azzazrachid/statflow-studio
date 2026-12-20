"""Deterministic command parser (brief §4.6): simple, unambiguous edits without a model, offline and instant.

"@Histogram bins 30, colour dark blue, no grid" → a change set for that node. Each clause must name a
parameter (by alias, label or id, in English, French or Arabic) and a value, or a value that only one
parameter accepts ("balanced classes"). Anything not understood is reported back: the caller then asks
the model or the user, and never applies part of a command silently.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from statflow_core.guide.references import norm
from statflow_core.nodes.i18n import translation
from statflow_core.nodes.manifest import NodeManifest
from statflow_core.nodes.validation import is_visible

# Colour names → a curated palette: the Okabe–Ito colours (colour-blind safe) and darker/lighter variants.
COLOURS: dict[str, str] = {
    "black": "#000000",
    "orange": "#e69f00",
    "sky blue": "#56b4e9",
    "light blue": "#56b4e9",
    "green": "#009e73",
    "bluish green": "#009e73",
    "teal": "#009e73",
    "yellow": "#f0e442",
    "blue": "#0072b2",
    "red": "#d55e00",
    "vermillion": "#d55e00",
    "purple": "#cc79a7",
    "pink": "#cc79a7",
    "reddish purple": "#cc79a7",
    "grey": "#999999",
    "gray": "#999999",
    "dark blue": "#1f3a93",
    "navy": "#1f3a93",
    "navy blue": "#1f3a93",
    "dark green": "#00664d",
    "dark red": "#a33d00",
    "dark orange": "#b37b00",
    "dark grey": "#555555",
    "dark gray": "#555555",
    "dark purple": "#8e4f77",
    "light grey": "#d9d9d9",
    "light gray": "#d9d9d9",
    "white": "#ffffff",
    "brown": "#8c5a2b",
    "light green": "#66c2a5",
    "light orange": "#f5c26b",
    # français
    "noir": "#000000",
    "bleu ciel": "#56b4e9",
    "bleu clair": "#56b4e9",
    "vert": "#009e73",
    "jaune": "#f0e442",
    "bleu": "#0072b2",
    "rouge": "#d55e00",
    "violet": "#cc79a7",
    "rose": "#cc79a7",
    "gris": "#999999",
    "bleu fonce": "#1f3a93",
    "bleu marine": "#1f3a93",
    "vert fonce": "#00664d",
    "rouge fonce": "#a33d00",
    "gris fonce": "#555555",
    "gris clair": "#d9d9d9",
    "blanc": "#ffffff",
    "marron": "#8c5a2b",
    "vert clair": "#66c2a5",
    # العربية
    "أسود": "#000000",
    "برتقالي": "#e69f00",
    "أزرق فاتح": "#56b4e9",
    "أخضر": "#009e73",
    "أصفر": "#f0e442",
    "أزرق": "#0072b2",
    "أحمر": "#d55e00",
    "بنفسجي": "#cc79a7",
    "وردي": "#cc79a7",
    "رمادي": "#999999",
    "أزرق داكن": "#1f3a93",
    "كحلي": "#1f3a93",
    "أخضر داكن": "#00664d",
    "أحمر داكن": "#a33d00",
    "أبيض": "#ffffff",
    "بني": "#8c5a2b",
}
NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "hundred": 100,
    "un": 1,
    "deux": 2,
    "trois": 3,
    "quatre": 4,
    "cinq": 5,
    "six ": 6,
    "dix": 10,
    "vingt": 20,
    "trente": 30,
    "quarante": 40,
    "cinquante": 50,
    "cent": 100,
}
FRACTION_WORDS = {
    "a quarter": 0.25,
    "quarter": 0.25,
    "un quart": 0.25,
    "half": 0.5,
    "a half": 0.5,
    "la moitie": 0.5,
    "moitie": 0.5,
    "a third": 1 / 3,
    "un tiers": 1 / 3,
    "a fifth": 0.2,
    "un cinquieme": 0.2,
    "ربع": 0.25,
    "نصف": 0.5,
    "ثلث": 1 / 3,
}
NEGATIONS = (
    r"(?:no|not|without|hide|remove|off|disable|none|sans|pas de|aucun|aucune|masquer|enlever|بدون|لا|إخفاء)"
)
POSITIVE = r"(?:show|with|add|on|enable|yes|avec|afficher|ajouter|oui|إظهار|مع)"
FILLER = {
    "to",
    "set",
    "change",
    "make",
    "use",
    "be",
    "is",
    "the",
    "of",
    "a",
    "an",
    "it",
    "at",
    "as",
    "with",
    "please",
    "en",
    "sur",
    "le",
    "la",
    "les",
    "de",
    "du",
    "des",
    "mettre",
    "mets",
    "utiliser",
    "egal",
    "equal",
    "into",
    "from",
    "for",
    "and",
    "et",
    "و",
    "إلى",
    "على",
}
SPLIT = re.compile(r"\s*(?:[,;،]|\band\b|\bet\b|\sو(?=\s))\s*", re.UNICODE)


@dataclass
class Parsed:
    changes: list[dict[str, Any]] = field(default_factory=list)
    unparsed: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return bool(self.changes) and not self.unparsed


def _clauses(text: str) -> list[str]:
    """Split on commas/and, but never inside quotes."""
    quoted: list[str] = []

    def keep(m: re.Match[str]) -> str:
        quoted.append(m.group(0))
        return f"\x00{len(quoted) - 1}\x00"

    masked = re.sub(r"\"[^\"]*\"|'[^']*'|«[^»]*»", keep, text)
    parts = [p for p in SPLIT.split(masked) if p and p.strip()]
    return [re.sub(r"\x00(\d+)\x00", lambda m: quoted[int(m.group(1))], p).strip() for p in parts]


def _phrases(manifest: NodeManifest) -> list[tuple[str, str]]:
    """(normalised phrase, parameter id), longest first."""
    trs = [translation(manifest, lang).get("parameters") or {} for lang in ("fr", "ar")]
    out: dict[tuple[str, str], None] = {}
    for spec in manifest.parameters:
        words = [spec["id"].replace("_", " "), str(spec.get("label") or "")]
        words += [str(a) for a in spec.get("aliases") or []]
        for tr in trs:
            words.append(str((tr.get(spec["id"]) or {}).get("label") or ""))
        for w in words:
            if norm(w):
                out[(norm(w), spec["id"])] = None
    return sorted(out, key=lambda kv: -len(kv[0]))


def _find(phrase: str, text: str) -> re.Match[str] | None:
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text)


def _rest(text: str) -> str:
    words = [w for w in text.split() if w not in FILLER]
    return " ".join(words)


def _number(rest: str, spec: dict[str, Any], original: str) -> float | None:
    unit = spec.get("unit")
    for words, value in sorted(FRACTION_WORDS.items(), key=lambda kv: -len(kv[0])):
        if _find(norm(words), rest) and unit in ("fraction", "percent"):
            return value if unit == "fraction" else value * 100
    m = re.search(r"(?<![\w.])(-?\d+(?:[.,]\d+)?)\s*(%|percent|pour cent|pourcent|بالمئة)?", original)
    if m:
        value = float(m.group(1).replace(",", "."))
        top = spec.get("maximum", spec.get("max"))
        fraction = unit == "fraction" or (unit is None and top is not None and float(top) <= 1)
        if m.group(2):
            return value / 100 if fraction else value
        if fraction and 1 < value <= 100:
            return value / 100  # "confidence 95" means 95 %
        return value
    for word, value in NUMBER_WORDS.items():
        if _find(word.strip(), rest):
            return float(value)
    return None


def _specs(manifest: NodeManifest) -> list[dict[str, Any]]:
    """Parameter specs with the option names of every language under ``_labels``."""
    trs = [translation(manifest, lang).get("parameters") or {} for lang in ("fr", "ar")]
    out = []
    for spec in manifest.parameters:
        spec = dict(spec)
        if spec["type"] == "enum":
            names: dict[str, list[str]] = {}
            for opt in spec.get("options") or []:
                opt = str(opt)
                names[opt] = [
                    opt,
                    opt.replace("_", " "),
                    str((spec.get("option_labels") or {}).get(opt) or ""),
                ]
                for tr in trs:
                    names[opt].append(
                        str(((tr.get(spec["id"]) or {}).get("option_labels") or {}).get(opt) or "")
                    )
            spec["_labels"] = names
        out.append(spec)
    return out


def squash_option(opt: str) -> str:
    return re.sub(r"[\W_]+", "", norm(opt))


NUMBER = re.compile(r"(?<![\w.#])-?\d+(?:[.,]\d+)?(?![\w])")


def _numbers(text: str) -> int:
    """Numbers in a clause, not counting hex colours or digits inside words (l1, x2)."""
    return len(NUMBER.findall(re.sub(r"#[0-9a-fA-F]{3,6}\b", " ", text)))


def _consumed(spec: dict[str, Any], value: Any, original: str) -> int:
    if spec["type"] in ("integer", "number"):
        return 1
    if spec["type"] == "string":
        return _numbers(original)  # a title may hold numbers
    if spec["type"] == "enum":
        return _numbers(str(value))
    return 0


def _head(label: str) -> str:
    """First word of an option label, without the explanation in brackets: "Équilibrés (…)" → "equilibres"."""
    words = norm(label.split("(")[0]).split()
    return words[0] if words else ""


def _option(spec: dict[str, Any], text: str) -> str | None:
    names: dict[str, list[str]] = spec.get("_labels") or {
        str(o): [str(o), str(o).replace("_", " "), str((spec.get("option_labels") or {}).get(o) or "")]
        for o in spec.get("options") or []
    }
    found: list[tuple[int, str]] = []
    for opt, labels in names.items():
        for name in labels:
            n = norm(name)
            if n and _find(n, text):
                found.append((len(n), opt))
    if not found:
        # "z-scores" for zscore: neighbouring words written together, singular or plural
        words = text.split()
        joined = {"".join(words[i : i + k]) for k in (1, 2) for i in range(len(words) - k + 1)}
        for opt in names:
            key = squash_option(opt)
            if len(key) >= 4 and (key in joined or key + "s" in joined):
                found.append((len(key), opt))
    if not found:
        # "classes équilibrées" for "Équilibrés (…)": the label's first word, matched on its stem
        words = text.split()
        for opt, labels in names.items():
            for name in labels[2:]:
                head = _head(name)
                if len(head) >= 6 and any(len(w) >= 6 and w[:6] == head[:6] for w in words):
                    found.append((len(head), opt))
    if not found:
        return None
    found.sort(reverse=True)
    best = [o for size, o in found if size == found[0][0]]
    return best[0] if len(set(best)) == 1 else None


def _colour(text: str) -> str | None:
    hexm = re.search(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", text)
    if hexm:
        return hexm.group(0).lower()
    low = norm(text)
    for name in sorted(COLOURS, key=len, reverse=True):
        if _find(norm(name), low):
            return COLOURS[name]
    return None


def _string(original: str, phrase: str) -> str | None:
    quoted = re.search(r"\"([^\"]*)\"|'([^']*)'|«\s*([^»]*?)\s*»", original)
    if quoted:
        return next(g for g in quoted.groups() if g is not None)
    # the original words after the parameter name (case kept), without "to" / ":" / "="
    words = original.split()
    target = phrase.split()
    k = len(target)
    for i in range(len(words) - k + 1):
        if [norm(w) for w in words[i : i + k]] == target:
            tail = " ".join(words[i + k :]).strip()
            tail = re.sub(r"^(?:to|:|=|as|en|à|sur)\s+", "", tail, flags=re.IGNORECASE).strip(" :=")
            return tail or None
    return None


def _value(spec: dict[str, Any], clause: str, original: str, phrase: str, columns: list[str]) -> Any:
    rest = _rest(clause.replace(phrase, " ", 1))
    ptype = spec["type"]
    if ptype == "boolean":
        if re.search(rf"(?<!\w){NEGATIONS}(?!\w)", clause):
            return False
        return not re.search(r"(?<!\w)(?:false|non)(?!\w)", rest)
    if ptype in ("integer", "number"):
        value = _number(rest, spec, original)
        if value is None:
            return None
        return int(value) if ptype == "integer" and float(value).is_integer() else value
    if ptype == "enum":
        return _option(spec, rest) or _option(spec, phrase)
    if ptype == "color":
        return _colour(original.replace(phrase, " ")) if rest else None
    if ptype in ("column", "columns", "level"):
        names = [c for c in columns if _find(norm(c), norm(original))]
        if ptype == "columns":
            return names or None
        return names[0] if len(names) == 1 else None
    if ptype == "string":
        return _string(original, phrase)
    return None


def parse(
    text: str,
    manifests: dict[str, NodeManifest],
    params: dict[str, dict[str, Any]],
    columns: dict[str, list[str]] | None = None,
) -> Parsed:
    """Parse ``text`` (mentions already removed) for the target nodes ``manifests`` (node id → manifest)."""
    out = Parsed()
    columns = columns or {}
    for original in _clauses(text):
        clause = norm(original)
        if not _rest(clause):
            continue
        hits: list[dict[str, Any]] = []
        for node_id, manifest in manifests.items():
            specs = {p["id"]: p for p in _specs(manifest)}
            change = None
            for phrase, pid in _phrases(manifest):
                if not _find(phrase, clause):
                    continue
                value = _value(specs[pid], clause, original, phrase, columns.get(node_id, []))
                if value is None:
                    continue
                if _numbers(original) > _consumed(specs[pid], value, original):
                    break  # numbers left over ("5-fold … repeated 3 times"): not a simple command
                change = {"node_id": node_id, "param": pid, "to": value}
                # "z-scores with a threshold of 3": an option of another setting in the same clause
                rest = f" {clause.replace(phrase, ' ', 1)} "
                for name in (specs[pid].get("_labels") or {}).get(str(value), [str(value)]):
                    if norm(name):
                        # words the value used are not read again
                        rest = re.sub(rf"(?<!\w){re.escape(norm(name))}(?!\w)", " ", rest)
                second = _value_only(node_id, manifest, rest, original, skip={pid}, colours=False)
                if second is not None:
                    hits.append(second)
                break
            if change is None:
                change = _value_only(node_id, manifest, clause, original)
                if change is not None and _numbers(original) > _consumed(
                    specs[change["param"]], change["to"], original
                ):
                    change = None  # "replace missing values with 0": the 0 would be lost
            if change is not None:
                hits.append(change)
        if not hits:
            out.unparsed.append(original)
            continue
        out.changes.extend(hits)
    _imply(out, manifests, params)
    return out


def _value_only(
    node_id: str,
    manifest: NodeManifest,
    clause: str,
    original: str,
    skip: set[str] | None = None,
    colours: bool = True,
) -> dict[str, Any] | None:
    """A clause with only a value: an option that one parameter accepts, or a colour for the fill."""
    specs = [p for p in _specs(manifest) if p["id"] not in (skip or set())]
    found = [(p["id"], _option(p, clause)) for p in specs if p["type"] == "enum"]
    found = [(pid, opt) for pid, opt in found if opt is not None]
    if len(found) == 1:
        return {"node_id": node_id, "param": found[0][0], "to": found[0][1]}
    if not colours:
        return None
    colour_specs = [p for p in manifest.parameters if p["type"] == "color"]
    colour = _colour(original)
    if colour and colour_specs and not found:
        return {"node_id": node_id, "param": colour_specs[0]["id"], "to": colour}
    return None


def _imply(out: Parsed, manifests: dict[str, NodeManifest], params: dict[str, dict[str, Any]]) -> None:
    """Settings shown only in another mode ("bins 30" needs a fixed number of bins): switch the mode too."""
    extra: list[dict[str, Any]] = []
    for node_id, manifest in manifests.items():
        specs = {p["id"]: p for p in manifest.parameters}
        state = {p["id"]: p.get("default") for p in manifest.parameters} | dict(params.get(node_id) or {})
        mine = [c for c in out.changes if c["node_id"] == node_id]
        for c in mine:
            state[c["param"]] = c["to"]
        for c in mine:
            spec = specs[c["param"]]
            if is_visible(spec, state):
                continue
            for key, want in (spec.get("visible_if") or {}).items():
                wanted = want if isinstance(want, list) else [want]
                if str(state.get(key)) in [str(w) for w in wanted]:
                    continue
                if any(x["node_id"] == node_id and x["param"] == key for x in out.changes + extra):
                    continue
                extra.append({"node_id": node_id, "param": key, "to": wanted[0], "implied": True})
                state[key] = wanted[0]
    out.changes = extra + out.changes


def explain(changes: list[dict[str, Any]], labels: dict[tuple[str, str], str]) -> str:
    """A short plain summary: "Bins 20 → 30; Bar colour #0072b2 → #1f3a93"."""
    parts = []
    for c in changes:
        name = labels.get((c.get("node_id", ""), c.get("param", "")), c.get("param", ""))
        parts.append(f"{name} {c.get('from')!s} → {c.get('to')!s}")
    return "; ".join(parts)
