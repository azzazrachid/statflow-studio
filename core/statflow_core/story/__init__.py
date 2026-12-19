"""Story Mode (lite): context → question → key finding → evidence → implication → action (ADR 0020).

Every sentence is either the user's own text or a template filled with numbers from one executed node;
each carries that node's id and the value keys it quotes, so the UI can link it back to its source.
Nothing here computes statistics.
"""

from __future__ import annotations

import html
import math
from dataclasses import asdict, dataclass, field
from typing import Any

import pandas as pd

from statflow_core import __version__
from statflow_core.graph.executor import topological_order
from statflow_core.graph.model import Workflow
from statflow_core.nodes.registry import NodeRegistry, get_registry
from statflow_core.reports.interpret import fmt_number
from statflow_core.stats import effects
from statflow_core.stats.report import Report

AUDIENCES = ("teacher", "manager", "executive", "public")
SECTIONS = ("context", "question", "finding", "evidence", "implication", "action")
OBSERVATIONAL = ("correlation", "regression", "chi", "crosstab", "logistic")

# effect-size keys in report values: (key, label, magnitude function)
EFFECTS: list[tuple[str, str, Any]] = [
    ("cohen_d", "Cohen's d", effects.d_magnitude),
    ("eta_sq", "η²", effects.eta_magnitude),
    ("r", "r", effects.r_magnitude),
    ("rho", "ρ", effects.r_magnitude),
    ("cramers_v", "Cramér's V", effects.v_magnitude),
    ("rank_biserial", "r (rank-biserial)", effects.r_magnitude),
    ("epsilon_sq", "ε²", effects.eta_magnitude),
]

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "context": "Context",
        "question": "Question",
        "finding": "Key finding",
        "evidence": "Evidence",
        "implication": "What it means",
        "action": "What to do",
        "data": "The analysis uses {rows} records and {cols} variables.",
        "ask": "What does the {title} tell us?",
        "effect": "The effect is {magnitude} ({label} = {value}), based on {n} cases.",
        "effect_plain": "Based on {n} cases, the difference or link is {magnitude}.",
        "effect_short": "{label} = {value} ({magnitude}), n = {n}.",
        "checks": "Assumption checks: {ok} passed, {caution} with caution, {problem} with problems.",
        "sig": "This pattern is unlikely to be chance alone, and its size is {magnitude}.",
        "sig_nosize": "This pattern is unlikely to be chance alone.",
        "sig_tiny": "The result is statistically clear but very small, so it may not matter in practice.",
        "nonsig": "The data do not show a reliable effect — which is not proof that there is none.",
        "causal": "It shows an association, not a cause.",
        "act_sig": "Consider acting on this finding, and check that it holds in new data.",
        "act_nonsig": "Do not base decisions on this difference; if it matters, collect more data.",
        "notes": "Notes",
        "footer": "Made with StatFlow Studio {v} — every number comes from an executed analysis step.",
        "empty": "No analysis results yet: run a test first.",
        "negligible": "negligible",
        "small": "small",
        "medium": "medium",
        "large": "large",
        "unknown": "unclear",
    },
    "fr": {
        "context": "Contexte",
        "question": "Question",
        "finding": "Résultat clé",
        "evidence": "Éléments de preuve",
        "implication": "Ce que cela signifie",
        "action": "Que faire",
        "data": "L'analyse porte sur {rows} observations et {cols} variables.",
        "ask": "Que nous apprend : {title} ?",
        "effect": "L'effet est {magnitude} ({label} = {value}), sur {n} cas.",
        "effect_plain": "Sur {n} cas, la différence ou le lien est {magnitude}.",
        "effect_short": "{label} = {value} ({magnitude}), n = {n}.",
        "checks": (
            "Vérifications des conditions : {ok} remplies, {caution} avec prudence, {problem} non remplies."
        ),
        "sig": "Ce résultat a peu de chances d'être dû au seul hasard, et son ampleur est {magnitude}.",
        "sig_nosize": "Ce résultat a peu de chances d'être dû au seul hasard.",
        "sig_tiny": (
            "Le résultat est statistiquement net mais très faible : il peut ne pas compter en pratique."
        ),
        "nonsig": "Les données ne montrent pas d'effet fiable — ce qui ne prouve pas qu'il n'y en a aucun.",
        "causal": "Il s'agit d'une association, pas d'une cause.",
        "act_sig": (
            "Envisagez d'agir sur ce résultat, et vérifiez qu'il se confirme sur de nouvelles données."
        ),
        "act_nonsig": (
            "Ne fondez pas de décision sur cette différence ; si elle compte, recueillez plus de données."
        ),
        "notes": "Remarques",
        "footer": "Réalisé avec StatFlow Studio {v} — chaque nombre provient d'une étape d'analyse exécutée.",
        "empty": "Pas encore de résultats d'analyse : lancez d'abord un test.",
        "negligible": "négligeable",
        "small": "faible",
        "medium": "moyenne",
        "large": "forte",
        "unknown": "incertaine",
    },
    "ar": {
        "context": "السياق",
        "question": "السؤال",
        "finding": "النتيجة الرئيسية",
        "evidence": "الأدلة",
        "implication": "ماذا يعني ذلك",
        "action": "ما العمل",
        "data": "يعتمد التحليل على {rows} سجلاً و{cols} متغيراً.",
        "ask": "ماذا يخبرنا {title}؟",
        "effect": "حجم الأثر {magnitude} ({label} = {value}) بناءً على {n} حالة.",
        "effect_plain": "بناءً على {n} حالة، الفرق أو العلاقة {magnitude}.",
        "effect_short": "{label} = {value} ({magnitude})، n = {n}.",
        "checks": "التحقق من الافتراضات: {ok} سليمة، {caution} بتحفظ، {problem} بمشكلات.",
        "sig": "يُستبعد أن يكون هذا النمط بالصدفة وحدها، وحجمه {magnitude}.",
        "sig_nosize": "يُستبعد أن يكون هذا النمط بالصدفة وحدها.",
        "sig_tiny": "النتيجة دالة إحصائياً لكنها صغيرة جداً، وقد لا تهم عملياً.",
        "nonsig": "لا تُظهر البيانات أثراً موثوقاً — وهذا ليس دليلاً على انعدامه.",
        "causal": "هذا ارتباط وليس سبباً.",
        "act_sig": "فكّر في التصرف بناءً على هذه النتيجة، وتحقق من ثباتها في بيانات جديدة.",
        "act_nonsig": "لا تبنِ قرارات على هذا الفرق؛ وإن كان مهماً فاجمع بيانات أكثر.",
        "notes": "ملاحظات",
        "footer": "أُنشئ باستخدام StatFlow Studio {v} — كل رقم مأخوذ من خطوة تحليل منفَّذة.",
        "empty": "لا توجد نتائج تحليل بعد: شغّل اختباراً أولاً.",
        "negligible": "ضئيل",
        "small": "صغير",
        "medium": "متوسط",
        "large": "كبير",
        "unknown": "غير واضح",
    },
}


@dataclass
class Sentence:
    text: str
    node: str | None = None  # executed node the sentence comes from (None: the user's own words)
    keys: list[str] = field(default_factory=list)  # report value keys quoted in the text
    suggested: bool = False  # template suggestion the user is expected to edit


@dataclass
class Section:
    id: str
    title: str
    sentences: list[Sentence] = field(default_factory=list)


@dataclass
class Story:
    title: str
    audience: str
    language: str
    main: str | None
    sections: list[Section]
    charts: list[str]  # executed chart node ids, in workflow order
    candidates: list[dict[str, str]]  # reports the user can choose as the key finding

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _report(res: Any) -> Report | None:
    if res is None or res.status not in ("done", "cached"):
        return None
    return next((v for v in res.outputs.values() if isinstance(v, Report)), None)


def _num(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _effect(values: dict[str, Any]) -> tuple[str, str, float, str] | None:
    for key, label, fn in EFFECTS:
        v = _num(values.get(key))
        if v is not None:
            return key, label, v, fn(v)
    return None


def _n(values: dict[str, Any]) -> tuple[list[str], int | None]:
    n = _num(values.get("n"))
    if n is not None:
        return ["n"], int(n)
    a, b = _num(values.get("n_a")), _num(values.get("n_b"))
    if a is not None and b is not None:
        return ["n_a", "n_b"], int(a + b)
    return [], None


def _pick_main(reports: list[tuple[str, Report]]) -> str | None:
    """The strongest clear result (smallest p below .05), else the first analysis with an answer."""
    sig = [(p, nid) for nid, r in reports if (p := _num(r.values.get("p"))) is not None and p < 0.05]
    if sig:
        return min(sig)[1]
    return next((nid for nid, r in reports if r.answer), reports[0][0] if reports else None)


def build_story(
    workflow: Workflow | dict[str, Any],
    results: dict[str, Any],
    *,
    audience: str = "manager",
    language: str = "en",
    title: str = "",
    context: str = "",
    question: str = "",
    action: str = "",
    main: str | None = None,
    registry: NodeRegistry | None = None,
) -> Story:
    wf = workflow if isinstance(workflow, Workflow) else Workflow.model_validate(workflow)
    registry = registry or get_registry()
    lang = language if language in TEXT else "en"
    audience = audience if audience in AUDIENCES else "manager"
    t = TEXT[lang]
    nodes = {n.id: n for n in wf.nodes}
    order = topological_order(wf)
    reports: list[tuple[str, Report]] = []
    charts: list[str] = []
    reader: tuple[str, pd.DataFrame] | None = None
    for nid in order:
        res = results.get(nid)
        if res is None or res.status not in ("done", "cached"):
            continue
        rep = _report(res)
        if rep is not None:
            reports.append((nid, rep))
        elif "chart" in res.outputs:
            charts.append(nid)
        elif reader is None and not registry.get(nodes[nid].type).inputs:
            table = next((v for v in res.outputs.values() if isinstance(v, pd.DataFrame)), None)
            if table is not None:
                reader = (nid, table)
    candidates = [{"id": nid, "title": nodes[nid].label or r.title} for nid, r in reports if r.answer]
    main = main if main in {c["id"] for c in candidates} else _pick_main(reports)
    sections = {s: Section(s, t[s]) for s in SECTIONS}
    if context.strip():
        sections["context"].sentences.append(Sentence(context.strip()))
    if reader is not None:
        rid, table = reader
        sections["context"].sentences.append(
            Sentence(t["data"].format(rows=len(table), cols=table.shape[1]), node=rid)
        )
    rep = dict(reports).get(main) if main else None
    if rep is None or main is None:
        sections["finding"].sentences.append(Sentence(t["empty"], suggested=True))
        return Story(title, audience, lang, None, list(sections.values()), charts, candidates)

    label = nodes[main].label or rep.title
    sections["question"].sentences.append(
        Sentence(question.strip())
        if question.strip()
        else Sentence(t["ask"].format(title=label), node=main, suggested=True)
    )
    p = _num(rep.values.get("p"))
    sections["finding"].sentences.append(Sentence(rep.answer, node=main, keys=["p"] if p is not None else []))

    eff = _effect(rep.values)
    n_keys, n = _n(rep.values)
    ev = sections["evidence"].sentences
    if audience == "teacher" and rep.technical:
        ev.append(Sentence(rep.technical, node=main, keys=list(rep.values)))
    if audience in ("teacher", "manager") and rep.explanation:
        ev.append(Sentence(rep.explanation, node=main))
    stated = audience in ("teacher", "manager") and eff is not None and eff[1] in rep.explanation
    if eff is not None and n is not None and not stated:
        key, elabel, value, size = eff
        fill = {"label": elabel, "value": fmt_number(value), "magnitude": t[size], "n": n}
        tpl = {
            "teacher": "effect_short",
            "manager": "effect",
            "executive": "effect",
            "public": "effect_plain",
        }
        ev.append(Sentence(t[tpl[audience]].format(**fill), node=main, keys=[key, *n_keys]))
    if audience == "teacher" and rep.checks:
        counts = {s: sum(c.status == s for c in rep.checks) for s in ("green", "amber", "red")}
        ev.append(
            Sentence(
                t["checks"].format(ok=counts["green"], caution=counts["amber"], problem=counts["red"]),
                node=main,
            )
        )
    if audience in ("teacher", "manager"):
        ev += [Sentence(f"{t['notes']}: {w}", node=main) for w in rep.warnings]

    imp = sections["implication"].sentences
    if p is not None:
        mag = eff[3] if eff else None
        if p >= 0.05:
            imp.append(Sentence(t["nonsig"], node=main, keys=["p"]))
        elif mag == "negligible":
            imp.append(Sentence(t["sig_tiny"], node=main, keys=["p", eff[0]] if eff else ["p"]))
        elif mag:
            imp.append(
                Sentence(t["sig"].format(magnitude=t[mag]), node=main, keys=["p", eff[0]] if eff else ["p"])
            )
        else:
            imp.append(Sentence(t["sig_nosize"], node=main, keys=["p"]))
        if p < 0.05 and any(k in nodes[main].type for k in OBSERVATIONAL):
            imp.append(Sentence(t["causal"], node=main))
    if action.strip():
        sections["action"].sentences.append(Sentence(action.strip()))
    elif p is not None:
        sections["action"].sentences.append(
            Sentence(t["act_sig" if p < 0.05 else "act_nonsig"], node=main, keys=["p"], suggested=True)
        )
    shown = charts[:1] if audience == "executive" else charts
    return Story(title or label, audience, lang, main, list(sections.values()), shown, candidates)


# ----------------------------------------------------------------------------- HTML export
STYLE = """
body{font-family:'Segoe UI',system-ui,'Noto Sans','Noto Sans Arabic',sans-serif;
max-width:46rem;
margin:2.5rem auto;

padding:0 1.25rem;
color:#1d2433;
line-height:1.6}

h1{font-size:1.9rem;
margin-bottom:.25rem}
h2{font-size:.8rem;
letter-spacing:.08em;
text-transform:uppercase;
color:#0b6e69;

margin:2rem 0 .4rem}
section.finding p{font-size:1.25rem;
font-weight:600}
figure{margin:1.5rem 0}

figure img{max-width:100%;
border:1px solid #e3e6ec;
border-radius:8px}
figcaption{font-size:.85rem;
color:#5b6475}

footer{margin-top:3rem;
padding-top:1rem;
border-top:1px solid #e3e6ec;
font-size:.8rem;
color:#5b6475}

@media (prefers-color-scheme:dark){body{background:#12151c;
color:#e6e9ef}
h2{color:#4fd1c5}
figure img{border-color:#2a2f3a}
}

"""


def to_html(
    story: Story,
    images: dict[str, list[str]] | None = None,
    *,
    footer: bool = True,
    chart_titles: dict[str, str] | None = None,
) -> str:
    """A single self-contained HTML page (charts as embedded PNGs rendered by the UI)."""
    t = TEXT[story.language]
    esc = html.escape
    rtl = story.language == "ar"
    parts = [
        "<!DOCTYPE html>",
        f'<html lang="{story.language}" dir="{"rtl" if rtl else "ltr"}"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        f"<title>{esc(story.title)}</title><style>{STYLE}</style></head><body>",
        f"<h1>{esc(story.title)}</h1>",
    ]
    for sec in story.sections:
        if not sec.sentences:
            continue
        parts.append(f'<section class="{sec.id}"><h2>{esc(sec.title)}</h2><p>')
        parts.append(
            " ".join(
                f'<span data-node="{esc(s.node)}">{esc(s.text)}</span>' if s.node else esc(s.text)
                for s in sec.sentences
            )
        )
        parts.append("</p></section>")
        if sec.id == "evidence":
            for cid in story.charts:
                for png in (images or {}).get(cid, []):
                    cap = esc((chart_titles or {}).get(cid, ""))
                    parts.append(
                        f'<figure><img alt="{cap}" src="data:image/png;base64,{esc(png)}">'
                        f"<figcaption>{cap}</figcaption></figure>"
                    )
    if footer:
        parts.append(f'<footer id="statflow-footer">{esc(t["footer"].format(v=__version__))}</footer>')
    parts.append("</body></html>")
    return "\n".join(parts)
