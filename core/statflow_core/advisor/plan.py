"""Question → analysis plan without AI (§5.3): match columns and question patterns in en / fr / ar.

The plan is a proposal shown as an editable card; nothing runs before the user approves it. Every choice
the planner makes is explained in ``notes`` so the user can see why a column got a role.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from typing import Any

from statflow_core.advisor import knowledge
from statflow_core.advisor.profile import ColumnProfile, DataProfile

GOALS = (
    "describe",
    "compare_groups",
    "compare_paired",
    "compare_to_value",
    "association",
    "correlation",
    "prediction",
    "reliability",
    "structure",
    "planning",
    "dimension_reduction",
    "clustering",
    "survival",
    "questionnaire",
)


@dataclass
class Plan:
    question: str = ""
    goal: str = ""
    outcome: str = ""
    group: str = ""
    predictors: list[str] = field(default_factory=list)
    variables: list[str] = field(default_factory=list)  # describe: several variables
    items: list[str] = field(default_factory=list)  # reliability / structure / questionnaire
    scales: dict[str, list[str]] = field(default_factory=dict)  # questionnaire: scale name -> items
    first: str = ""
    second: str = ""
    time: str = ""  # survival: time until the event or the end of follow-up
    event: str = ""  # survival: column saying whether the event happened
    mu: float | None = None
    design: str = "independent"  # independent | paired | one_sample
    observational: bool = True
    causal_words: list[str] = field(default_factory=list)
    confidence: str = "low"  # low | medium | high
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Plan:
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        plan = cls(**known)
        if plan.goal and plan.goal not in GOALS:
            raise ValueError(f"Unknown goal '{plan.goal}'")
        return plan


# ----------------------------------------------------------------------------- text normalisation
_ARABIC_DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u0640]")


def normalise(text: str) -> str:
    """Case-fold, remove Latin accents and Arabic diacritics, unify alef/yaa forms, punctuation → space."""
    t = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)  # camelCase column names
    t = _ARABIC_DIACRITICS.sub("", t.casefold())
    t = t.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}))
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c) or c >= "\u0600")
    t = re.sub(r"[_\-/]", " ", t)
    t = re.sub(r"[^\w\s.]", " ", t)
    return re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)  # keep decimal points only (12.5), not sentence ends


def _stem(word: str) -> str:
    """Light plural stripping (en/fr) and the Arabic article: grades→grade, classes→class, niveaux→niveau."""
    if word.startswith("ال") and len(word) > 4:
        return word[2:]
    if len(word) <= 3:
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith(("ches", "shes", "sses", "xes", "zes")):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    if word.endswith("ing") and len(word) > 6 and word.isascii():
        return word[:-3]  # studying → study, recommending → recommend
    if word.endswith("aux") or word.endswith("eux"):
        return word[:-1]
    return word


# Everyday words → the words column names usually use (applied to the question only; kept small and generic).
SYNONYMS = {
    "time": "hour",
    "men": "male",
    "man": "male",
    "boy": "male",
    "women": "female",
    "woman": "female",
    "girl": "female",
    "sex": "gender",
    "mark": "grade",
    "result": "grade",
    "satisfied": "satisfaction",
    "old": "age",
    "older": "age",
    "younger": "age",
    "young": "age",
    "salary": "income",
    "wage": "income",
    "pay": "income",
    "note": "grade",
    "temp": "hour",
    "heure": "hour",
    "homme": "male",
    "femme": "female",
    "sexe": "gender",
    "genre": "gender",
    "revenu": "income",
    "salaire": "income",
    "درجه": "grade",
    "علامه": "grade",
    "عمر": "age",
    "ذكور": "male",
    "اناث": "female",
    "جنس": "gender",
    "ساعات": "hour",
    "دخل": "income",
    "رضا": "satisfaction",
    # everyday words in French and Arabic for common English column names
    "finale": "final",
    "nota": "grade",
    "assiduite": "attendance",
    "presence": "attendance",
    "tutorat": "tutoring",
    "soutien": "tutoring",
    "mathematique": "math",
    "math": "math",
    "etude": "study",
    "filiere": "track",
    "parcours": "track",
    "faculte": "faculty",
    "annee": "year",
    "recommander": "recommend",
    "نهائيه": "final",
    "نهائي": "final",
    "مسار": "track",
    "شعبه": "track",
    "حضور": "attendance",
    "دراسه": "study",
    "رياضيات": "math",
    "كليه": "faculty",
    "سنه": "year",
}


def _tokens(text: str) -> list[str]:
    return [_stem(w) for w in normalise(text).split() if w]


def _question_tokens(text: str) -> list[str]:
    """Question tokens with a synonym appended after each word that has one (positions stay meaningful)."""
    out: list[str] = []
    for w in _tokens(text):
        out.append(w)
        if w in SYNONYMS:
            out.append(_stem(SYNONYMS[w]))
    return out


STOPWORDS = {
    "the",
    "a",
    "an",
    "of",
    "in",
    "on",
    "and",
    "or",
    "to",
    "is",
    "are",
    "do",
    "does",
    "did",
    "with",
    "by",
    "for",
    "from",
    "than",
    "between",
    "who",
    "what",
    "which",
    "how",
    "my",
    "our",
    "their",
    "there",
    "that",
    "this",
    "score",
    "level",
    "number",
    "total",
    "value",
    "le",
    "la",
    "les",
    "des",
    "de",
    "du",
    "et",
    "ou",
    "en",
    "est",
    "sont",
    "un",
    "une",
    "que",
    "qui",
    "entre",
    "par",
    "pour",
    "avec",
    "في",
    "من",
    "على",
    "و",
    "هل",
    "بين",
    "عن",
    "الى",
    "ما",
    "id",
    "student",
    "students",
    "people",
    "participant",
    "participants",
}

# Goal patterns (normalised, without accents), most specific first.
GOAL_PATTERNS: list[tuple[str, list[str]]] = [
    (
        "planning",
        [
            r"sample size",
            r"how many (participants|people|respondents|subjects)",
            r"\bpower\b",
            r"taille d.?echantillon",
            r"combien de (participants|personnes)",
            r"حجم العينه",
        ],
    ),
    (
        "survival",
        [
            r"\bsurvival\b",
            r"surviv",
            r"kaplan",
            r"log.?rank",
            r"hazard",
            r"time to event",
            r"how long until",
            r"censored",
            r"courbe de survie",
            r"\bsurvie\b",
            r"duree jusqu",
            r"البقاء",
            r"النجاة",
            r"زمن الحدث",
            r"خطر",
        ],
    ),
    (
        "reliability",
        [
            r"reliab",
            r"internal consistency",
            r"cronbach",
            r"\balpha\b",
            r"\bomega\b",
            r"fiabilit",
            r"coherence interne",
            r"ثبات",
            r"اتساق",
        ],
    ),
    (
        "dimension_reduction",
        [
            r"principal component",
            r"\bpca\b",
            r"\bacp\b",
            r"dimension reduction",
            r"reduce .*variables",
            r"composantes principales",
            r"المكونات الرئيسية",
            r"تحليل المكونات",
        ],
    ),
    (
        "structure",
        [
            r"factor (analysis|structure)",
            r"underlying (factor|dimension)",
            r"dimension",
            r"group (the )?items",
            r"analyse factorielle",
            r"structure factorielle",
            r"التحليل العاملي",
            r"ابعاد",
        ],
    ),
    (
        "compare_to_value",
        [
            r"(above|below|greater than|less than|different from|more than|higher than|lower than|"
            r"exceed\w*|equal to|superieur\w* a|inferieur\w* a|different\w* de|اكثر من|اقل من|اعلي من)"
            r"\s*(the |a |of )?-?\d"
        ],
    ),
    (
        "compare_paired",
        [
            r"before and after",
            r"before after",
            r"\bpre\b.*\bpost\b",
            r"pre ?test",
            r"post ?test",
            r"between (the )?(first|two) (and|measure)",
            r"chang(e|ed) (from|between)",
            r"\bavant\b.*\bapres\b",
            r"قبل.*بعد",
        ],
    ),
    (
        "prediction",
        [
            r"predict",
            r"explain",
            r"which (factors|variables)",
            r"determin",
            r"\bmodel\b",
            r"predi",
            r"expliqu",
            r"facteurs",
            r"يتنبا",
            r"تنبؤ",
            r"تفسير",
        ],
    ),
    (
        "correlation",
        [
            r"correlat",
            r"relat",
            r"associat",
            r"link",
            r"go together",
            r"connected",
            r"lien",
            r"relation",
            r"correl",
            r"علاقه",
            r"ارتباط",
        ],
    ),
    (
        "clustering",
        [
            r"\bcluster",
            r"segment",
            r"typolog",
            r"group (the )?(cases|students|people|respondents)",
            r"regroup",
            r"classification automatique",
            r"segmentation",
            r"تصنيف",
            r"تجمع",
            r"عنقود",
        ],
    ),
    (
        "compare_groups",
        [
            r"differ",
            r"compar",
            r"higher",
            r"lower",
            r"better",
            r"worse",
            r"more than",
            r"less than",
            r"\bvs\b",
            r"versus",
            r"between",
            r"plus (eleve|haut|bas)",
            r"meilleur",
            r"different",
            r"فرق",
            r"مقارنه",
            r"اعلي",
            r"افضل",
            r"يختلف",
        ],
    ),
    (
        "describe",
        [
            r"describ",
            r"average",
            r"\bmean\b",
            r"distribut",
            r"how many",
            r"summar",
            r"typical",
            r"overview",
            r"profile",
            r"decri",
            r"moyenne",
            r"repartition",
            r"وصف",
            r"متوسط",
            r"توزيع",
        ],
    ),
    # last: the specific goals above win ("is my questionnaire's scale reliable?" is about reliability)
    (
        "questionnaire",
        [
            r"questionnaire",
            r"\bsurvey",
            r"\bmy scales\b",
            r"\blikert\b",
            r"enquete",
            r"sondage",
            r"\bechelles?\b",
            r"استبيان",
            r"استبانه",
            r"استماره",
            r"مقاييس",
        ],
    ),
]

EXPERIMENT = [
    r"random",
    r"experiment",
    r"\btrial\b",
    r"assigned",
    r"aleatoire",
    r"experience",
    r"عشوائ",
    r"تجربه",
]
EVENT_WORDS = r"event|status|statut|censor|death|deces|outcome|evenement|الحدث|الحاله"
TIME_WORDS = r"time|duration|duree|month|week|day|year|follow|delay|delai|survival|زمن|مده|شهر|سنه|يوم"
NUMBER = re.compile(r"(?<![\w.])(-?\d+(?:[.,]\d+)?)(?![\w.])")
RANGE = re.compile(r"\b([a-z_]+?)(\d+)\s*(?:to|-|–|a|الى)\s*(?:\1)?(\d+)\b")
SPAN = re.compile(r"\b([a-z_]+\d+)\s*(?:to|through|–|a|jusqu a|الى)\s*([a-z_]+\d+)\b")
COMPARE_WORDS = r"higher|lower|more than|less than|differ|compare|plus|moins|اعلى|اقل|يختلف"


@dataclass
class _Match:
    column: ColumnProfile
    score: float
    position: int
    via: str


def _column_phrases(col: ColumnProfile) -> list[tuple[list[str], str]]:
    phrases = [(_tokens(col.name), "name")]
    if col.label:
        phrases.append((_tokens(col.label), "label"))
    return phrases


def match_columns(question: str, prof: DataProfile) -> list[_Match]:
    """Columns mentioned in the question (by name, label or one of their category values), in order."""
    q_tokens = _question_tokens(question)
    q_text = " " + " ".join(q_tokens) + " "
    found: list[_Match] = []
    for col in prof.columns:
        best: _Match | None = None
        for words, via in _column_phrases(col):
            content = [w for w in words if w not in STOPWORDS] or words
            if not content:
                continue
            hits = [w for w in content if f" {w} " in q_text]
            if not hits:
                continue
            score = len(hits) / len(content)
            if len(content) > 1 and score < 0.5:
                continue
            pos = min(q_tokens.index(w) for w in hits)
            if best is None or score > best.score:
                best = _Match(col, score, pos, via)
        if (
            (best is None or best.score < 1)
            and col.levels
            and col.measure != "scale"
            and len(col.levels) <= 12
        ):
            for level in col.levels:
                lv = [w for w in _tokens(level) if w not in STOPWORDS]
                if lv and all(f" {w} " in q_text for w in lv) and len(" ".join(lv)) > 2:
                    best = _Match(col, 0.7, q_tokens.index(lv[0]), f"value '{level}'")
                    break
        if best is not None:
            found.append(best)
    # a partial match through a word that several columns share (e.g. 'study' in study_hours and study_mode)
    # is ambiguous and dropped; full matches always stay
    shared: dict[str, int] = {}
    for col in prof.columns:
        for w in {w for words, _ in _column_phrases(col) for w in words}:
            shared[w] = shared.get(w, 0) + 1
    kept = []
    for m in found:
        if m.score >= 1 or m.via.startswith("value"):
            kept.append(m)
            continue
        col_words = {w for words, _ in _column_phrases(m.column) for w in words}
        hits = [w for w in col_words if f" {w} " in q_text and w not in STOPWORDS]
        if hits and all(shared.get(w, 0) == 1 for w in hits):
            kept.append(m)
    kept.sort(key=lambda m: (m.position, -m.score))
    return kept


def _detect_goal(norm_q: str) -> str:
    for goal, patterns in GOAL_PATTERNS:
        if any(re.search(p, norm_q) for p in patterns):
            return goal
    return ""


def _is_groupable(c: ColumnProfile) -> bool:
    return c.measure in ("nominal", "binary", "ordinal") and 2 <= c.unique <= 30


def _is_numeric_outcome(c: ColumnProfile) -> bool:
    return c.kind == "numeric" and c.measure in ("scale", "ordinal") and not _is_identifier(c)


def _is_identifier(c: ColumnProfile) -> bool:
    name = normalise(c.name)
    return (c.kind != "numeric" and c.unique == c.n and c.n > 30) or bool(
        re.search(r"(^|\s)(id|code|key)$", name)
    )


def _causal_words(question: str) -> list[str]:
    norm = " " + normalise(question) + " "
    words: list[str] = []
    for lang_words in knowledge.pitfalls()["causal_language"]["words"].values():
        for w in lang_words:
            if f" {normalise(w).strip()} " in norm:
                words.append(w)
    return words


def group_scales(items: list[str]) -> dict[str, list[str]]:
    """Group rating items into scales by their name without the item number (sat1..sat4 -> sat)."""
    groups: dict[str, list[str]] = {}
    for name in items:
        stem = re.sub(r"[_\s.-]*\d+[a-z]?$", "", name, flags=re.IGNORECASE)
        if stem and stem != name:
            groups.setdefault(stem, []).append(name)
    scales = {k: v for k, v in groups.items() if len(v) >= 2}
    if not scales and len(items) >= 2:
        scales = {"scale": list(items)}
    return scales


def plan_from_question(question: str, prof: DataProfile) -> Plan:
    plan = Plan(question=question.strip())
    norm_q = " ".join(_tokens(question))
    raw_norm = normalise(question)
    matches = [m for m in match_columns(question, prof) if not _is_identifier(m.column)]
    cols = [m.column for m in matches]
    for m in matches:
        plan.notes.append(f"'{m.column.name}' recognised in the question (by {m.via}).")
    plan.goal = _detect_goal(raw_norm) or _detect_goal(norm_q)
    plan.observational = not any(re.search(p, raw_norm) for p in EXPERIMENT)
    plan.causal_words = _causal_words(question)
    numbers = [float(n.replace(",", ".")) for n in NUMBER.findall(question)]

    numeric = [c for c in cols if _is_numeric_outcome(c)]
    by_value = {m.column.name for m in matches if m.via.startswith("value")}
    # columns named in the question come before columns found only through one of their values
    groupable = sorted((c for c in cols if _is_groupable(c)), key=lambda c: c.name in by_value)

    # items for questionnaires: explicit range (q1 to q8), mentioned columns, or every rating-type column
    if plan.goal in ("reliability", "structure"):
        rng = RANGE.search(normalise(question))
        items: list[str] = []
        if rng:
            prefix, a, b = rng.group(1), int(rng.group(2)), int(rng.group(3))
            items = [
                c.name
                for c in prof.columns
                if re.fullmatch(rf"{prefix}_?(\d+)", normalise(c.name).replace(" ", ""))
                and a <= int(re.findall(r"\d+", c.name)[-1]) <= b
            ]
        span = SPAN.search(normalise(question)) if not items else None
        if span:
            names = [normalise(c.name).replace(" ", "") for c in prof.columns]
            a_name, b_name = span.group(1).replace("_", ""), span.group(2).replace("_", "")
            if a_name in names and b_name in names and names.index(a_name) < names.index(b_name):
                items = [
                    c.name
                    for c in prof.columns[names.index(a_name) : names.index(b_name) + 1]
                    if not _is_identifier(c)
                ]
        if not items:
            items = [c.name for c in numeric if c.likert] or [c.name for c in numeric]
        if len(items) < 2:
            items = [c.name for c in prof.columns if c.likert and not _is_identifier(c)]
            if items:
                plan.notes.append(
                    "All rating-scale columns were taken as items; remove any that do not belong."
                )
        plan.items = items
        plan.confidence = "high" if len(items) >= 3 else "low"
        return plan

    if plan.goal in ("dimension_reduction", "clustering"):
        plan.variables = [c.name for c in numeric]
        plan.confidence = (
            "high" if len(plan.variables) >= 3 else "medium" if len(plan.variables) >= 2 else "low"
        )
        if plan.variables:
            plan.notes.append(
                "The numeric variables mentioned are analysed together; remove any that do not belong."
            )
        return plan

    if plan.goal == "survival":
        time_col = (
            numeric[0]
            if numeric
            else next(
                (c for c in prof.columns if c.kind == "numeric" and re.search(TIME_WORDS, normalise(c.name))),
                None,
            )
        )
        plan.time = time_col.name if time_col else ""
        others = [c for c in cols if c.name != plan.time]
        hinted = next((c for c in others if re.search(EVENT_WORDS, normalise(c.name))), None)
        event = (
            hinted
            or next((c for c in prof.columns if re.search(EVENT_WORDS, normalise(c.name))), None)
            or next((c for c in others if c.measure in ("binary", "nominal", "ordinal")), None)
        )
        plan.event = event.name if event else ""
        group = next((c for c in groupable if c.name not in (plan.time, plan.event)), None)
        plan.group = group.name if group else ""
        plan.predictors = [c.name for c in numeric[1:] if c.name != plan.time]
        plan.confidence = "high" if plan.time and plan.event else "medium" if plan.time else "low"
        return plan

    if plan.goal == "planning":
        plan.confidence = "medium"
        return plan

    if plan.goal == "questionnaire":
        plan.items = [c.name for c in prof.columns if c.likert and not _is_identifier(c)]
        plan.scales = group_scales(plan.items)
        if plan.scales:
            plan.notes.append(
                "Scales were recognised from the item names ("
                + ", ".join(f"{k}: {len(v)} items" for k, v in plan.scales.items())
                + "); edit them if some items belong elsewhere."
            )
        plan.confidence = "high" if any(len(v) >= 3 for v in plan.scales.values()) else "low"
        return plan

    # infer the goal from the kinds of columns when no wording matched
    if not plan.goal:
        if len(numeric) >= 1 and groupable:
            plan.goal = "compare_groups"
        elif len(numeric) >= 2:
            plan.goal = "correlation"
        elif len(groupable) >= 2:
            plan.goal = "association"
        elif cols:
            plan.goal = "describe"
        if plan.goal:
            plan.notes.append("The kind of analysis was inferred from the variables mentioned.")

    # route by measurement levels
    if (
        plan.goal == "compare_groups"
        and len(numeric) >= 2
        and not groupable
        and re.search(r"before|after|avant|apres|pre|post|قبل|بعد", raw_norm)
    ):
        plan.goal = "compare_paired"
    if plan.goal in ("compare_groups", "correlation") and not numeric and len(groupable) >= 2:
        plan.goal = "association"
    if plan.goal == "correlation" and len(numeric) == 1 and groupable:
        plan.goal = "compare_groups"
    if plan.goal == "compare_groups" and numeric and not groupable and numbers:
        plan.goal = "compare_to_value"
    same_scale = len(numeric) == 2 and (
        (numeric[0].likert and numeric[1].likert)
        or re.sub(r"\d+$", "", numeric[0].name) == re.sub(r"\d+$", "", numeric[1].name)
    )
    if (
        plan.goal in ("compare_groups", "correlation")
        and same_scale
        and not groupable
        and re.search(COMPARE_WORDS, raw_norm)
    ):
        plan.goal = "compare_paired"  # two answers of the same people on the same scale
    if plan.goal == "compare_groups" and len(numeric) >= 2 and not groupable:
        plan.goal = "correlation"

    if plan.goal == "describe":
        plan.variables = [c.name for c in cols] or [
            c.name for c in prof.columns if not _is_identifier(c) and c.kind != "datetime"
        ]
        plan.outcome = plan.variables[0] if plan.variables else ""
    elif plan.goal == "compare_groups":
        outcome = numeric[0] if numeric else next((c for c in cols if c.measure == "ordinal"), None)
        group = next((c for c in groupable if outcome is None or c.name != outcome.name), None)
        plan.outcome = outcome.name if outcome else ""
        plan.group = group.name if group else ""
    elif plan.goal == "compare_paired":
        plan.design = "paired"
        if len(numeric) >= 2:
            plan.first, plan.second = numeric[0].name, numeric[1].name
    elif plan.goal == "compare_to_value":
        plan.design = "one_sample"
        plan.outcome = numeric[0].name if numeric else ""
        plan.mu = numbers[0] if numbers else None
    elif plan.goal == "association":
        cats = [c for c in cols if _is_groupable(c)]
        if len(cats) >= 2:
            plan.group, plan.outcome = cats[0].name, cats[1].name
        elif cats:
            plan.group = cats[0].name
    elif plan.goal == "correlation":
        if len(numeric) >= 2:
            plan.outcome, plan.predictors = numeric[-1].name, [c.name for c in numeric[:-1]]
            if len(numeric) == 2:
                plan.outcome, plan.predictors = numeric[1].name, [numeric[0].name]
    elif plan.goal == "prediction":
        keyword = re.search(r"predict|explain|predi|expliqu|determin|يتنبا|تفسير", raw_norm)
        kw_pos = len(raw_norm[: keyword.start()].split()) if keyword else 0
        usable = [c for c in cols if c.measure in ("scale", "binary", "ordinal", "nominal")]
        after = [m.column for m in matches if m.position >= kw_pos and m.column in usable]
        outcome_col = after[0] if after else (usable[0] if usable else None)
        if outcome_col is not None:
            plan.outcome = outcome_col.name
            plan.predictors = [c.name for c in usable if c.name != outcome_col.name]
        if plan.outcome and not plan.predictors:
            plan.predictors = [
                c.name
                for c in prof.columns
                if c.name != plan.outcome
                and not _is_identifier(c)
                and (
                    c.measure in ("scale", "binary")
                    or (c.measure in ("nominal", "ordinal") and c.unique <= 6)
                )
            ][:6]
            if plan.predictors:
                plan.notes.append(
                    "No predictors were named, so StatFlow proposed some; keep only those that make sense."
                )

    filled = {
        "describe": bool(plan.variables),
        "compare_groups": bool(plan.outcome and plan.group),
        "compare_paired": bool(plan.first and plan.second),
        "compare_to_value": bool(plan.outcome and plan.mu is not None),
        "association": bool(plan.outcome and plan.group),
        "correlation": bool(plan.outcome and plan.predictors),
        "prediction": bool(plan.outcome and plan.predictors),
        "dimension_reduction": len(plan.variables) >= 2,
        "clustering": len(plan.variables) >= 2,
        "survival": bool(plan.time and plan.event),
    }.get(plan.goal, False)
    explicit = bool(_detect_goal(raw_norm))
    plan.confidence = "high" if filled and explicit else "medium" if filled else "low"
    if not plan.goal:
        plan.notes.append("StatFlow could not tell what you want to know; choose the kind of analysis below.")
    return plan
