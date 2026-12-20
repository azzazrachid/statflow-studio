# ruff: noqa: E501  (translated sentences read better on one line)
"""Agent roles (ADR 0028): what each one looks at, when it takes part, and its rules-based messages.

Each role's deterministic part reads only the evidence ledger, so a debate with AI off is still a real
debate built from computed facts. A model part (``model.py``) may add arguments with the same evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from statflow_core.guide.agents.ledger import Ledger
from statflow_core.guide.agents.schema import AgentMessage, Objection


@dataclass(frozen=True)
class Role:
    id: str
    uses_model: bool  # False: deterministic only (the Assumption Checker computes, it does not argue)
    always: bool  # False: only when the design calls for it (Econometrician)
    focus: str  # what its model part is asked to do


ROLES: dict[str, Role] = {
    "data_analyst": Role(
        "data_analyst",
        True,
        True,
        "describe what the data are: types, levels, n, missing values, and what that allows",
    ),
    "methodologist": Role(
        "methodologist",
        True,
        True,
        "propose the most appropriate method from the knowledge base for the plan, and say why",
    ),
    "assumption_checker": Role(
        "assumption_checker", False, True, "report the assumption checks computed on the data"
    ),
    "econometrician": Role(
        "econometrician",
        True,
        False,
        "look at repeated measures, time, panels and causal claims, and what they mean for the method",
    ),
    "critical_reviewer": Role(
        "critical_reviewer",
        True,
        True,
        "challenge the plan: p-hacking, leakage, causal claims, small samples, multiple testing",
    ),
    "moderator": Role("moderator", False, True, "run the debate and write the recommendation"),
}

NAMES = {
    "en": {
        "data_analyst": "Data Analyst",
        "methodologist": "Methodologist",
        "assumption_checker": "Assumption Checker",
        "econometrician": "Econometrician",
        "critical_reviewer": "Critical Reviewer",
        "moderator": "Moderator",
    },
    "fr": {
        "data_analyst": "Analyste des données",
        "methodologist": "Méthodologue",
        "assumption_checker": "Vérificateur des conditions",
        "econometrician": "Économètre",
        "critical_reviewer": "Relecteur critique",
        "moderator": "Modérateur",
    },
    "ar": {
        "data_analyst": "محلل البيانات",
        "methodologist": "خبير المنهجية",
        "assumption_checker": "مدقق الشروط",
        "econometrician": "خبير الاقتصاد القياسي",
        "critical_reviewer": "المراجع الناقد",
        "moderator": "المنسّق",
    },
}

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "data": "The data have {n} rows. {cols}",
        "col": "{name} is {measure} with {missing} missing values and {unique} distinct values",
        "col_levels": "{name} is {measure} with {missing} missing values; levels {levels}, the smallest has {smallest} rows",
        "kb_propose": "The knowledge base lists {method} for this plan: {reason}",
        "kb_alts": "Other methods in the knowledge base for this plan: {names}.",
        "kb_none": "No method in StatFlow's knowledge base fits this plan: {problems}",
        "checks_ok": "Checks for {method}: {items}. None failed.",
        "checks_red": "Checks for {method}: {items}. A check failed, so {method} should not be used as is.",
        "checks_none": "{method} has no assumption checks to compute for this plan.",
        "review_ok": "I found no p-hacking request, causal wording, small sample or uncorrected multiple testing in this plan.",
        "review_found": "Points to address before relying on the result: {items}.",
        "causal": "the question uses causal wording ('{word}') on observational data: the result can show an association, not a cause",
        "small": "only {n} rows (fewer than {t}): tests have little power and checks are unreliable",
        "small_group": "the smallest group of {col} has {n} rows (fewer than {t})",
        "multiple": "{k} tests in the workflow without correction: the chance of at least one false positive is {risk} %",
        "unsound": "the request itself is a problem ({code}); see the warning",
        "econ_repeated": "{col} repeats ({unique} values for {rows} rows): rows from the same unit are not independent",
        "econ_time": "{col} looks like time ({unique} values): observations close in time may be correlated",
        "econ_panel": "repeated units over time form a panel; panel models (fixed or random effects) are not in StatFlow's knowledge base",
        "econ_causal": "a causal claim from observational data needs a design (experiment, instrument, difference-in-differences) that this data and StatFlow's methods do not provide",
        "econ_none": "Nothing in the data suggests repeated measures, time dependence or a causal design.",
        "econ_alt": "Mixed-effects, GEE and panel models would handle this but are not in the knowledge base.",
    },
    "fr": {
        "data": "Les données comptent {n} lignes. {cols}",
        "col": "{name} est {measure}, avec {missing} valeurs manquantes et {unique} valeurs distinctes",
        "col_levels": "{name} est {measure}, avec {missing} valeurs manquantes ; modalités {levels}, la plus petite compte {smallest} lignes",
        "kb_propose": "La base de connaissances indique {method} pour ce plan : {reason}",
        "kb_alts": "Autres méthodes de la base pour ce plan : {names}.",
        "kb_none": "Aucune méthode de la base de connaissances de StatFlow ne convient : {problems}",
        "checks_ok": "Vérifications pour {method} : {items}. Aucune n'échoue.",
        "checks_red": "Vérifications pour {method} : {items}. Une vérification échoue : {method} ne doit pas être utilisé tel quel.",
        "checks_none": "{method} n'a pas de condition à vérifier pour ce plan.",
        "review_ok": "Je ne vois ni p-hacking, ni formulation causale, ni petit échantillon, ni tests multiples non corrigés dans ce plan.",
        "review_found": "Points à traiter avant de se fier au résultat : {items}.",
        "causal": "la question emploie une formulation causale (« {word} ») sur des données d'observation : le résultat montre une association, pas une cause",
        "small": "seulement {n} lignes (moins de {t}) : les tests ont peu de puissance et les vérifications sont peu fiables",
        "small_group": "le plus petit groupe de {col} compte {n} lignes (moins de {t})",
        "multiple": "{k} tests sans correction dans le workflow : la probabilité d'au moins un faux positif est de {risk} %",
        "unsound": "la demande elle-même pose problème ({code}) ; voir l'avertissement",
        "econ_repeated": "{col} se répète ({unique} valeurs pour {rows} lignes) : les lignes d'une même unité ne sont pas indépendantes",
        "econ_time": "{col} ressemble à une variable de temps ({unique} valeurs) : des observations proches dans le temps peuvent être corrélées",
        "econ_panel": "des unités répétées dans le temps forment un panel ; les modèles de panel (effets fixes ou aléatoires) ne sont pas dans la base de connaissances de StatFlow",
        "econ_causal": "une affirmation causale à partir de données d'observation demande un plan (expérience, instrument, doubles différences) que ces données et les méthodes de StatFlow n'offrent pas",
        "econ_none": "Rien dans les données n'indique des mesures répétées, une dépendance temporelle ou un plan causal.",
        "econ_alt": "Les modèles mixtes, GEE et de panel conviendraient mais ne sont pas dans la base de connaissances.",
    },
    "ar": {
        "data": "تضم البيانات {n} صفًا. {cols}",
        "col": "{name} من نوع {measure} وفيه {missing} قيم مفقودة و{unique} قيم مختلفة",
        "col_levels": "{name} من نوع {measure} وفيه {missing} قيم مفقودة؛ الفئات {levels}، وأصغرها فيها {smallest} صفًا",
        "kb_propose": "تقترح قاعدة المعرفة {method} لهذه الخطة: {reason}",
        "kb_alts": "طرق أخرى في قاعدة المعرفة لهذه الخطة: {names}.",
        "kb_none": "لا توجد طريقة في قاعدة معرفة StatFlow تناسب هذه الخطة: {problems}",
        "checks_ok": "فحوص {method}: {items}. لم يفشل أي فحص.",
        "checks_red": "فحوص {method}: {items}. فشل أحد الفحوص، فلا ينبغي استخدام {method} كما هو.",
        "checks_none": "لا توجد شروط يمكن حسابها لـ {method} في هذه الخطة.",
        "review_ok": "لم أجد في هذه الخطة طلبًا للتلاعب بقيمة p ولا صياغة سببية ولا عينة صغيرة ولا اختبارات متعددة دون تصحيح.",
        "review_found": "نقاط يجب معالجتها قبل الاعتماد على النتيجة: {items}.",
        "causal": "يستخدم السؤال صياغة سببية («{word}») على بيانات رصدية: يمكن للنتيجة أن تُظهر ارتباطًا لا سببًا",
        "small": "{n} صفًا فقط (أقل من {t}): قوة الاختبارات ضعيفة والفحوص غير موثوقة",
        "small_group": "أصغر مجموعة في {col} فيها {n} صفًا (أقل من {t})",
        "multiple": "{k} اختبارات في سير العمل دون تصحيح: احتمال نتيجة إيجابية زائفة واحدة على الأقل {risk} %",
        "unsound": "الطلب نفسه يطرح مشكلة ({code})؛ انظر التحذير",
        "econ_repeated": "{col} يتكرر ({unique} قيمة لـ {rows} صفًا): صفوف الوحدة نفسها ليست مستقلة",
        "econ_time": "{col} يبدو متغيرًا زمنيًا ({unique} قيمة): الملاحظات المتقاربة زمنيًا قد تكون مترابطة",
        "econ_panel": "الوحدات المتكررة عبر الزمن تشكل بيانات طولية؛ نماذج البيانات الطولية ليست في قاعدة معرفة StatFlow",
        "econ_causal": "الادعاء السببي من بيانات رصدية يحتاج تصميمًا (تجربة، متغير أداتي، فروق مزدوجة) لا توفره هذه البيانات ولا طرق StatFlow",
        "econ_none": "لا شيء في البيانات يشير إلى قياسات متكررة أو اعتماد زمني أو تصميم سببي.",
        "econ_alt": "النماذج المختلطة وGEE ونماذج البيانات الطولية تناسب ذلك لكنها ليست في قاعدة المعرفة.",
    },
}


def t(lang: str, key: str, **kw: Any) -> str:
    return TEXT.get(lang, TEXT["en"]).get(key, TEXT["en"][key]).format(**kw)


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def name(role: str, lang: str) -> str:
    return NAMES.get(lang, NAMES["en"]).get(role, role)


def active_roles(ledger: Ledger) -> list[str]:
    """Roles taking part: all of them, plus the Econometrician when a design sign is present."""
    design = {f.ref for f in ledger.by_source("design")} - {"design:paired"}
    return [r for r, role in ROLES.items() if role.always or design]


# ----------------------------------------------------------------------------- rules-based messages
def data_analyst(led: Ledger, plan: Any, lang: str) -> AgentMessage:
    cols, refs = [], ["profile:n_rows"]
    focus = [c for c in (plan.outcome, plan.group, plan.first, plan.second, *plan.predictors) if c]
    for c in dict.fromkeys(focus):
        m, miss, uniq = (led.get(f"profile:{c}:{k}") for k in ("measure", "missing", "unique"))
        if m is None or miss is None or uniq is None:
            continue
        refs += [m.ref, miss.ref, uniq.ref]
        small, levels = led.get(f"profile:{c}:smallest_level"), led.get(f"profile:{c}:levels")
        if small is not None and levels is not None:
            refs += [small.ref, levels.ref]
            cols.append(
                t(
                    lang,
                    "col_levels",
                    name=c,
                    measure=m.value,
                    missing=miss.value,
                    levels=", ".join(map(str, levels.value)),
                    smallest=small.value,
                )
            )
        else:
            cols.append(t(lang, "col", name=c, measure=m.value, missing=miss.value, unique=uniq.value))
    n = led.facts["profile:n_rows"].value
    return AgentMessage(
        role="data_analyst",
        stance="inform",
        claim=t(lang, "data", n=n, cols="; ".join(cols) + ("." if cols else "")),
        evidence=refs,
        confidence=1.0,
    )


def methodologist(led: Ledger, rec: Any, lang: str) -> AgentMessage:
    chosen = rec.recommended
    if chosen is None:
        probs = [f.ref for f in led.by_source("advisor") if f.ref.startswith("advisor:problem:")]
        return AgentMessage(
            role="methodologist",
            stance="inform",
            claim=t(lang, "kb_none", problems=" ".join(rec.problems)),
            evidence=probs,
            confidence=1.0,
        )
    others = [o.name for o in rec.options if o is not chosen]
    claim = t(lang, "kb_propose", method=chosen.name, reason=chosen.reason)
    if others:
        claim += " " + t(lang, "kb_alts", names=", ".join(others))
    evidence = [f"kb:{chosen.id}", *[r for r in ("plan:goal", "plan:design") if r in led.facts]]
    return AgentMessage(
        role="methodologist",
        stance="propose",
        claim=claim,
        method=chosen.id,
        evidence=evidence,
        confidence=0.8,
    )


def assumption_checker(
    led: Ledger, rec: Any, lang: str, *, prefix: str = "", changes: list[Any] | None = None, round_: int = 1
) -> list[AgentMessage]:
    """Checks of the first three options; with ``prefix``/``changes``, of a plan variant an agent proposed."""
    out = []
    for o in rec.options[:3]:
        checks = [f for f in led.by_source("check") if f.ref.startswith(f"{prefix}check:{o.id}:")]
        if not checks:
            out.append(
                AgentMessage(
                    role="assumption_checker",
                    stance="inform",
                    claim=t(lang, "checks_none", method=o.name),
                    method=o.id,
                    plan_changes=changes or [],
                    round=round_,
                    evidence=[f"{prefix}kb:{o.id}"],
                    confidence=1.0,
                )
            )
            continue
        items = "; ".join(f"{f.label.split(': ', 1)[-1]} {f.value['status']}" for f in checks)
        red = [f for f in checks if f.value["status"] == "red"]
        out.append(
            AgentMessage(
                role="assumption_checker",
                stance="oppose" if red else "support",
                claim=t(lang, "checks_red" if red else "checks_ok", method=o.name, items=items),
                method=o.id,
                plan_changes=changes or [],
                round=round_,
                evidence=[f.ref for f in checks],
                confidence=1.0,
                objections=[
                    Objection(
                        text=f"{f.label}: {f.value['detail']}",
                        severity="blocker",
                        code="failed_check",
                        target=o.id,
                    )
                    for f in red
                ],
            )
        )
    return out


def critical_reviewer(led: Ledger, lang: str) -> AgentMessage:
    found: list[tuple[str, str, str]] = []  # (code, sentence, ref)
    for f in led.by_source("rule"):
        code = f.ref.split(":", 1)[1]
        v = f.value if isinstance(f.value, dict) else {}
        if code == "causal_language":
            found.append((code, t(lang, "causal", word=v.get("word", "")), f.ref))
        elif code == "small_sample":
            found.append((code, t(lang, "small", n=v["n"], t=v["threshold"]), f.ref))
        elif code == "small_group":
            found.append(
                ("small_sample", t(lang, "small_group", col=v["column"], n=v["n"], t=v["threshold"]), f.ref)
            )
        elif code == "multiple_testing":
            found.append((code, t(lang, "multiple", k=v["k"], risk=v["risk"]), f.ref))
        elif code in ("p_hacking", "multiple_tests", "causal"):
            found.append((code, t(lang, "unsound", code=code), f.ref))
    if not found:
        return AgentMessage(
            role="critical_reviewer", stance="inform", claim=t(lang, "review_ok"), evidence=[], confidence=0.7
        )
    severity = {"p_hacking": "blocker"}
    return AgentMessage(
        role="critical_reviewer",
        stance="inform",
        claim=t(lang, "review_found", items="; ".join(s for _, s, _ in found)),
        evidence=[r for _, _, r in found],
        confidence=0.9,
        objections=[Objection(text=s, severity=severity.get(c, "warning"), code=c) for c, s, _ in found],  # type: ignore[arg-type]
    )


def econometrician(led: Ledger, lang: str) -> AgentMessage:
    items: list[tuple[str, str]] = []
    for f in led.by_source("design"):
        key = f.ref.split(":", 1)[1]
        if key == "repeated_ids":
            items += [
                (t(lang, "econ_repeated", col=v["column"], unique=v["unique"], rows=v["rows"]), f.ref)
                for v in f.value
            ]
        elif key == "time":
            items += [(t(lang, "econ_time", col=v["column"], unique=v["unique"]), f.ref) for v in f.value]
        elif key == "panel":
            items.append((t(lang, "econ_panel"), f.ref))
        elif key == "causal":
            items.append((t(lang, "econ_causal"), f.ref))
    if not items:
        return AgentMessage(
            role="econometrician", stance="inform", claim=t(lang, "econ_none"), confidence=0.6
        )
    codes = {
        "repeated_ids": "dependence",
        "time": "dependence",
        "panel": "dependence",
        "causal": "causal_design",
    }
    return AgentMessage(
        role="econometrician",
        stance="inform",
        claim=_cap("; ".join(s for s, _ in items))
        + "."
        + (" " + t(lang, "econ_alt") if any(r.split(":", 1)[1] != "causal" for _, r in items) else ""),
        evidence=list(dict.fromkeys(r for _, r in items)),
        confidence=0.8,
        objections=[
            Objection(text=s, severity="warning", code=codes.get(r.split(":", 1)[1], "design"))
            for s, r in items
        ],
    )
