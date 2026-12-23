# ruff: noqa: E501  (translated messages and multilingual patterns read better on one line)
"""Statistical assistance in an assistant turn (brief §4.5, §7): no model needed, nothing changed silently.

* ``unsound``: requests that would make the analysis misleading (removing outliers to reach significance,
  many tests without correction, causal claims from observational data) get a warning instead of an action.
* ``path``: "what happens between cleaning and regression" — each step on the path with rows and columns
  before and after, from an actual run.
* ``appropriateness``: "is logistic regression appropriate?" — the Method Advisor and the check node, run
  on the data (cached, not added to the canvas unless the user asks), with traffic lights and alternatives.
* ``troubleshoot``: "why is my regression failing?" — the node's error and setting problems in plain words,
  with a change set for what can be fixed automatically.

Every number in these answers comes from a run or from the data; the texts are templates.
"""

from __future__ import annotations

import contextlib
import copy
import re
from typing import Any

import pandas as pd

from statflow_core.graph import Workflow
from statflow_core.guide.references import _ancestors, _descendants, candidates, entries, norm
from statflow_core.guide.tools import GuideSession
from statflow_core.nodes.i18n import localized_manifest

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "p_hacking": (
            "I will not remove values in order to reach significance: choosing which data to keep after "
            "seeing the p-value makes the p-value meaningless (p-hacking). What you can do instead: decide "
            "the outlier rule before looking at the result and report it; report the result with and "
            "without the extreme values (a sensitivity check); or use a test that resists extreme values "
            "(Mann-Whitney, Kruskal-Wallis, or a winsorized analysis)."
        ),
        "multiple_tests": (
            "Running {k} tests on the same data raises the chance of at least one false alarm to about "
            "{risk}% at the 5% level, if no effect exists. Choose the tests that answer your question, or "
            "correct the p-values with “Correct for multiple tests” (Holm), or use Discoveries, which "
            "controls the false discovery rate. Nothing was changed."
        ),
        "multiple_tests_unknown": (
            "Running many tests on the same data raises the chance of a false alarm. Choose the tests that "
            "answer your question, or correct the p-values with “Correct for multiple tests” (Holm), or use "
            "Discoveries, which controls the false discovery rate. Nothing was changed."
        ),
        "causal": (
            "These data were observed, not produced by an experiment where the cause was assigned at "
            "random, so an analysis can show an association but not that one thing causes another. I can "
            "test the association and word the result that way (“is associated with”), and list other "
            "explanations (third variables, reverse direction). Nothing was changed."
        ),
        "path_title": "From {start} to {end}, the data go through {n} steps:",
        "path_step": "{i}. {label}: {text}",
        "path_rows": " ({rin} → {rout} rows, {cin} → {cout} columns)",
        "path_rows_out": " ({rout} rows, {cout} columns)",
        "path_rows_in": " (reads {rin} rows)",
        "path_none": "{start} and {end} are not connected in the workflow.",
        "path_unknown": "I could not find “{phrase}” in the workflow.",
        "path_not_run": "did not run ({status})",
        "appr_title": "Checks for {node}, computed on your data:",
        "appr_unchanged": "Nothing was changed.",
        "appr_counts": "{green} fine, {amber} caution, {red} problems, {grey} not checkable from the data.",
        "appr_advisor_ok": "StatFlow's knowledge base lists {method} for this kind of outcome ({reason}).",
        "appr_advisor_no": "StatFlow's knowledge base does not list {method} for this plan: {reason}",
        "appr_alternatives": "Alternatives to consider: {items}.",
        "appr_nothing": "Nothing was changed. You can add these checks to the canvas.",
        "appr_no_node": (
            "There is no {method} node on the canvas. Add one (or ask the Flow Guide your question) and "
            "I will check it on your data."
        ),
        "appr_which": "Which analysis do you mean? Select its node or mention it with @.",
        "appr_failed": "The checks could not run: {message}",
        "verified": "in the knowledge base",
        "unverified": "not in knowledge base",
        "available": "available in StatFlow",
        "trouble_error": "{node} stopped: {message}",
        "trouble_why": "Why: {why}",
        "trouble_fix": "What to do: {fix}",
        "trouble_upstream": "{node} could not run because an earlier step stopped: {upstream}.",
        "trouble_ok": "{node} runs without error.",
        "trouble_warnings": "Notes: {warnings}",
        "trouble_settings": "Settings to check: {issues}",
        "trouble_proposal": "The proposal resets the invalid settings to their defaults.",
        "trouble_none": "No node is failing at the moment.",
    },
    "fr": {
        "p_hacking": (
            "Je ne retirerai pas de valeurs pour atteindre la significativité : choisir les données à garder "
            "après avoir vu la valeur p lui ôte tout sens (p-hacking). À la place : fixez la règle des "
            "valeurs aberrantes avant de regarder le résultat et indiquez-la ; donnez le résultat avec et "
            "sans les valeurs extrêmes (analyse de sensibilité) ; ou utilisez un test qui résiste aux "
            "valeurs extrêmes (Mann-Whitney, Kruskal-Wallis, ou une analyse winsorisée)."
        ),
        "multiple_tests": (
            "Faire {k} tests sur les mêmes données porte le risque d'au moins une fausse alerte à environ "
            "{risk} % au seuil de 5 %, s'il n'existe aucun effet. Choisissez les tests qui répondent à votre "
            "question, ou corrigez les valeurs p avec « Corriger pour des tests multiples » (Holm), ou "
            "utilisez Découvertes, qui contrôle le taux de fausses découvertes. Rien n'a été modifié."
        ),
        "multiple_tests_unknown": (
            "Faire de nombreux tests sur les mêmes données augmente le risque de fausse alerte. Choisissez "
            "les tests qui répondent à votre question, ou corrigez les valeurs p avec « Corriger pour des "
            "tests multiples » (Holm), ou utilisez Découvertes. Rien n'a été modifié."
        ),
        "causal": (
            "Ces données ont été observées, pas produites par une expérience où la cause est attribuée au "
            "hasard : une analyse peut montrer une association, pas qu'une chose en cause une autre. Je peux "
            "tester l'association et formuler le résultat ainsi (« est associé à »), et lister d'autres "
            "explications (variables tierces, sens inverse). Rien n'a été modifié."
        ),
        "path_title": "De {start} à {end}, les données passent par {n} étapes :",
        "path_step": "{i}. {label} : {text}",
        "path_rows": " ({rin} → {rout} lignes, {cin} → {cout} colonnes)",
        "path_rows_out": " ({rout} lignes, {cout} colonnes)",
        "path_rows_in": " (lit {rin} lignes)",
        "path_none": "{start} et {end} ne sont pas reliés dans le flux.",
        "path_unknown": "Je ne trouve pas « {phrase} » dans le flux.",
        "path_not_run": "n'a pas tourné ({status})",
        "appr_title": "Vérifications pour {node}, calculées sur vos données :",
        "appr_unchanged": "Rien n'a été modifié.",
        "appr_counts": "{green} correctes, {amber} à surveiller, {red} problèmes, {grey} non vérifiables à partir des données.",
        "appr_advisor_ok": "La base de connaissances de StatFlow propose {method} pour ce type de résultat ({reason}).",
        "appr_advisor_no": "La base de connaissances de StatFlow ne propose pas {method} pour ce plan : {reason}",
        "appr_alternatives": "Alternatives à envisager : {items}.",
        "appr_nothing": "Rien n'a été modifié. Vous pouvez ajouter ces vérifications au canevas.",
        "appr_no_node": (
            "Il n'y a pas de nœud {method} sur le canevas. Ajoutez-en un (ou posez votre question au Guide) "
            "et je le vérifierai sur vos données."
        ),
        "appr_which": "De quelle analyse parlez-vous ? Sélectionnez son nœud ou mentionnez-le avec @.",
        "appr_failed": "Les vérifications n'ont pas pu tourner : {message}",
        "verified": "dans la base de connaissances",
        "unverified": "hors base de connaissances",
        "available": "disponible dans StatFlow",
        "trouble_error": "{node} s'est arrêté : {message}",
        "trouble_why": "Pourquoi : {why}",
        "trouble_fix": "Que faire : {fix}",
        "trouble_upstream": "{node} n'a pas pu tourner car une étape précédente s'est arrêtée : {upstream}.",
        "trouble_ok": "{node} tourne sans erreur.",
        "trouble_warnings": "Remarques : {warnings}",
        "trouble_settings": "Réglages à vérifier : {issues}",
        "trouble_proposal": "La proposition remet les réglages non valides à leur valeur par défaut.",
        "trouble_none": "Aucun nœud n'est en erreur pour le moment.",
    },
    "ar": {
        "p_hacking": (
            "لن أحذف قيمًا للوصول إلى الدلالة الإحصائية: اختيار البيانات التي تُحفظ بعد رؤية قيمة p يُفقدها "
            "معناها (p-hacking). يمكنك بدلًا من ذلك: تحديد قاعدة القيم المتطرفة قبل النظر في النتيجة وذكرها؛ "
            "أو عرض النتيجة مع القيم المتطرفة وبدونها (تحليل الحساسية)؛ أو استخدام اختبار يقاوم القيم "
            "المتطرفة (مان-ويتني، كروسكال-واليس، أو تحليل بعد التقليم)."
        ),
        "multiple_tests": (
            "إجراء {k} اختبارًا على البيانات نفسها يرفع احتمال إنذار كاذب واحد على الأقل إلى نحو {risk}% عند "
            "مستوى 5% إذا لم يكن هناك أي أثر. اختر الاختبارات التي تجيب عن سؤالك، أو صحّح قيم p بعقدة «تصحيح "
            "الاختبارات المتعددة» (هولم)، أو استخدم الاكتشافات التي تضبط معدل الاكتشافات الكاذبة. لم يتغير شيء."
        ),
        "multiple_tests_unknown": (
            "إجراء اختبارات كثيرة على البيانات نفسها يرفع احتمال الإنذار الكاذب. اختر الاختبارات التي تجيب عن "
            "سؤالك، أو صحّح قيم p بعقدة «تصحيح الاختبارات المتعددة» (هولم)، أو استخدم الاكتشافات. لم يتغير شيء."
        ),
        "causal": (
            "هذه البيانات مرصودة وليست ناتجة عن تجربة وُزِّع فيها السبب عشوائيًا، لذا يمكن للتحليل أن يُظهر "
            "ارتباطًا لا أن شيئًا يسبب آخر. يمكنني اختبار الارتباط وصياغة النتيجة على هذا النحو («يرتبط بـ»)، "
            "وذكر تفسيرات أخرى (متغيرات ثالثة، الاتجاه المعاكس). لم يتغير شيء."
        ),
        "path_title": "من {start} إلى {end} تمر البيانات بـ {n} خطوات:",
        "path_step": "{i}. {label}: {text}",
        "path_rows": " ({rin} ← {rout} صفًا، {cin} ← {cout} عمودًا)",
        "path_rows_out": " ({rout} صفًا، {cout} عمودًا)",
        "path_rows_in": " (تقرأ {rin} صفًا)",
        "path_none": "{start} و{end} غير متصلتين في سير العمل.",
        "path_unknown": "لم أجد «{phrase}» في سير العمل.",
        "path_not_run": "لم تُشغَّل ({status})",
        "appr_title": "فحوص {node}، محسوبة على بياناتك:",
        "appr_unchanged": "لم يتغير شيء.",
        "appr_counts": "{green} سليمة، {amber} تدعو للحذر، {red} مشكلات، {grey} لا يمكن فحصها من البيانات.",
        "appr_advisor_ok": "تقترح قاعدة معارف StatFlow {method} لهذا النوع من النتائج ({reason}).",
        "appr_advisor_no": "لا تقترح قاعدة معارف StatFlow {method} لهذه الخطة: {reason}",
        "appr_alternatives": "بدائل يمكن النظر فيها: {items}.",
        "appr_nothing": "لم يتغير شيء. يمكنك إضافة هذه الفحوص إلى اللوحة.",
        "appr_no_node": "لا توجد عقدة {method} على اللوحة. أضف واحدة (أو اطرح سؤالك على الدليل) وسأفحصها على بياناتك.",
        "appr_which": "أي تحليل تقصد؟ اختر عقدته أو اذكرها بـ @.",
        "appr_failed": "تعذّر تشغيل الفحوص: {message}",
        "verified": "في قاعدة المعارف",
        "unverified": "ليس في قاعدة المعارف",
        "available": "متاح في StatFlow",
        "trouble_error": "توقفت {node}: {message}",
        "trouble_why": "السبب: {why}",
        "trouble_fix": "ما العمل: {fix}",
        "trouble_upstream": "لم تُشغَّل {node} لأن خطوة سابقة توقفت: {upstream}.",
        "trouble_ok": "تعمل {node} دون خطأ.",
        "trouble_warnings": "ملاحظات: {warnings}",
        "trouble_settings": "إعدادات يجب مراجعتها: {issues}",
        "trouble_proposal": "يعيد الاقتراح الإعدادات غير الصالحة إلى قيمها الافتراضية.",
        "trouble_none": "لا توجد عقدة متوقفة حاليًا.",
    },
}
MARK = {"green": "✓", "amber": "!", "red": "✗", "grey": "?"}

# --------------------------------------------------------------------------------------- patterns
_REMOVE = r"(?:remove|delete|drop|exclude|get rid of|take out|supprim\w*|enlev\w*|retir\w*|exclu\w*|احذف|أزل|حذف|استبعد)"
_OUTLIER = r"(?:outliers?|extreme|aberrant\w*|extrem\w*|atypique\w*|متطرف\w*|شاذ\w*)"
_SIGNIF = r"(?:significan\w*|signific\w*|p ?<|p-value|p value|valeur p|دال\w*|دلال\w*)"
_ALL = r"(?:all|every|each|any combination of|tous|toutes|chaque|كل)"
_VARS = r"(?:variables?|columns?|pairs?|combinations?|colonnes?|paires?|المتغيرات|الأعمدة|الأزواج)"
_TEST = r"(?:test\w*|compar\w*|correlat\w*|run|اختبر|قارن)"
_PROVE = r"(?:prove|proves|show that|demonstrate|confirm that|prouv\w*|montr\w* que|demontr\w*|confirm\w* que|أثبت|يثبت|بيّن أن|بين أن)"
_CAUSE = r"(?:causes?|caused|leads? to|effect of|cause\w*|provoqu\w*|entrain\w*|يسبب|تسبب|يؤدي)"

APPROPRIATE = re.compile(
    r"(?<!\w)(?:appropriate|suitable|the right (?:method|test|model|analysis|choice)|a good (?:choice|idea|method)|"
    r"ok to use|okay to use|fine to use|valid (?:here|for)|can i use|should i use|adapte\w*|appropri\w*|convien\w*|"
    r"puis-je utiliser|faut-il utiliser)(?!\w)|مناسب|ملائم|يصلح"
)
TROUBLE = re.compile(
    r"(?<!\w)(?:fail\w*|error\w*|not working|doesn'?t work|does not work|broken|crash\w*|wrong with|stopp\w*|"
    r"echou\w*|erreur\w*|ne marche pas|ne fonctionne pas|plante\w*|bloque\w*)(?!\w)|خطأ|فشل|تفشل|لا تعمل|لا يعمل|توقف"
)
BETWEEN = re.compile(r"(?:^|\s)(?:between|entre|بين)\s+(.+)$")
METHODS: list[tuple[str, str]] = [
    (r"logisti|لوجستي", "stats.logistic_regression"),
    (r"linear regression|regression lineaire|الانحدار الخطي", "stats.linear_regression"),
    (r"(?<!\w)anova(?!\w)|analyse de (?:la )?variance|تحليل التباين", "stats.anova_oneway"),
    (r"(?<!\w)t[- ]?tests?(?!\w)|test t(?!\w)|test de student|اختبار ت", "stats.t_test"),
    (r"correlation|ارتباط", "stats.correlation"),
    (r"chi[- ]?(?:square|2|carre)|khi|كاي", "stats.chi_square"),
    (r"mann[- ]?whitney", "stats.mann_whitney"),
    (r"kruskal", "stats.kruskal_wallis"),
    (r"wilcoxon", "stats.wilcoxon"),
]
CHECK_NODES = {"stats.logistic_regression": "stats.logistic_checks"}
# alternatives by failing check; ``kb`` is the method id in knowledge/methods.yaml when there is one
ALTERNATIVES: dict[str, list[dict[str, Any]]] = {
    "separation": [
        {
            "name": "penalised logistic regression (Goal: Predict, with a penalty)",
            "kb": None,
            "available": True,
        },
        {"name": "Firth's bias-reduced logistic regression", "kb": None, "available": False},
    ],
    "events_per_variable": [
        {
            "name": "fewer predictors, or penalised logistic regression (Goal: Predict)",
            "kb": None,
            "available": True,
        }
    ],
    "outcome": [{"name": "penalised logistic regression (Goal: Predict)", "kb": None, "available": True}],
    "independence": [
        {"name": "mixed-effects logistic regression", "kb": None, "available": False},
        {"name": "GEE logistic regression", "kb": None, "available": False},
    ],
    "linearity": [{"name": "a transformation or splines of the predictor", "kb": None, "available": False}],
}


def _t(lang: str, key: str, **kw: Any) -> str:
    table = TEXT.get(lang, TEXT["en"])
    return table.get(key, TEXT["en"][key]).format(**kw)


def _labels(session: GuideSession) -> dict[str, str]:
    return {e.id: e.display for e in entries(session.workflow, session.registry)}


def _table(res: Any) -> pd.DataFrame | None:
    if res is None or res.status not in ("done", "cached"):
        return None
    return next((v for v in res.outputs.values() if isinstance(v, pd.DataFrame)), None)


# --------------------------------------------------------------------------------------- unsound
def unsound(session: GuideSession, question: str, lang: str) -> tuple[str, str] | None:
    """(warning code, message) for a request that would make the analysis misleading."""
    low = norm(question)
    if re.search(_REMOVE, low) and re.search(_OUTLIER, low) and re.search(_SIGNIF, low):
        return "p_hacking", _t(lang, "p_hacking")
    if re.search(
        rf"{_TEST}.*{_ALL} (?:the |les |des )?{_VARS}|{_ALL} (?:the |les |des )?{_VARS}.*{_TEST}", low
    ):
        numeric = _numeric_columns(session)
        if numeric >= 3:
            k = numeric * (numeric - 1) // 2 if re.search(r"pair|paire|correlat|الأزواج", low) else numeric
            risk = round((1 - 0.95**k) * 100)
            return "multiple_tests", _t(lang, "multiple_tests", k=k, risk=risk)
        return "multiple_tests", _t(lang, "multiple_tests_unknown")
    if re.search(rf"{_PROVE}.*{_CAUSE}", low):
        return "causal", _t(lang, "causal")
    return None


def _numeric_columns(session: GuideSession) -> int:
    try:
        df = session.table()
    except Exception:
        return 0
    return int(sum(pd.api.types.is_numeric_dtype(df[c]) for c in df.columns))


# --------------------------------------------------------------------------------------- path
def _split_sides(rest: str) -> tuple[str, str] | None:
    m = re.search(r"\s+(?:and|et)\s+|\s+و\s*", rest)
    if not m:
        return None
    return rest[: m.start()].strip(" ?.!"), rest[m.end() :].strip(" ?.!")


def path(session: GuideSession, question: str, lang: str) -> str | None:
    m = BETWEEN.search(question.strip())
    if not m:
        return None
    sides = _split_sides(m.group(1))
    if sides is None:
        return None
    wf = session.workflow
    groups: list[set[str]] = []
    for side in sides:
        ids = candidates(side, wf, session.registry)
        if not ids:
            # neither side names a node: an ordinary question ("a difference between men and women")
            return _t(lang, "path_unknown", phrase=side) if groups else None
        groups.append(set(ids))
    if groups[0] == groups[1]:
        return None  # both sides are the same node: no path to explain
    labels = _labels(session)
    a, b = groups
    on_path = (a | _descendants(wf, a, direct=False)) & (b | _ancestors(wf, b, direct=False))
    if not (on_path & a and on_path & b):
        a, b = b, a  # the user named them in the other order
        on_path = (a | _descendants(wf, a, direct=False)) & (b | _ancestors(wf, b, direct=False))
    start = ", ".join(labels[i] for i in labels if i in a)
    end = ", ".join(labels[i] for i in labels if i in b)
    if not (on_path & a and on_path & b):
        return _t(lang, "path_none", start=start, end=end)
    results = session.executor.run(Workflow.model_validate(wf), language=lang)
    order = [n["id"] for n in wf["nodes"]]
    from statflow_core.graph.executor import topological_order

    with contextlib.suppress(Exception):
        order = topological_order(Workflow.model_validate(wf))
    steps = [nid for nid in order if nid in on_path]
    lines = [_t(lang, "path_title", start=start, end=end, n=len(steps))]
    for i, nid in enumerate(steps, 1):
        node = session.node(nid)
        res = results.get(nid)
        manifest = localized_manifest(session.registry.get(node["type"]), lang)
        if res is None or res.status not in ("done", "cached"):
            text = _t(lang, "path_not_run", status=res.status if res else "pending")
        else:
            report = next((v for v in res.outputs.values() if hasattr(v, "answer")), None)
            text = (
                (res.info or {}).get("interpretation")
                or (report.answer if report is not None else "")
                or str((manifest.get("help") or {}).get("summary") or manifest.get("name", ""))
            )
        line = _t(lang, "path_step", i=i, label=labels.get(nid, nid), text=str(text).strip())
        out = _table(res)
        parents = [e["source"] for e in wf["edges"] if e["target"] == nid]
        inp = next((t for t in (_table(results.get(p)) for p in parents) if t is not None), None)
        analysis = res is not None and any(hasattr(v, "answer") for v in res.outputs.values())
        if analysis and inp is not None:
            line += _t(lang, "path_rows_in", rin=len(inp))
        elif out is not None and inp is not None:
            line += _t(lang, "path_rows", rin=len(inp), rout=len(out), cin=inp.shape[1], cout=out.shape[1])
        elif out is not None:
            line += _t(lang, "path_rows_out", rout=len(out), cout=out.shape[1])
        lines.append(line)
    return "\n".join(lines)


# --------------------------------------------------------------------------------------- method targets
def method_type(question: str) -> str | None:
    low = norm(question)
    return next((t for pat, t in METHODS if re.search(pat, low)), None)


def method_nodes(session: GuideSession, kind: str) -> list[str]:
    return [n["id"] for n in session.workflow["nodes"] if str(n["type"]).startswith(kind)]


def _parent_edge(session: GuideSession, node_id: str) -> dict[str, Any] | None:
    return next(
        (e for e in session.workflow["edges"] if e["target"] == node_id and e.get("target_port") == "table"),
        next((e for e in session.workflow["edges"] if e["target"] == node_id), None),
    )


# --------------------------------------------------------------------------------------- appropriateness
def appropriateness(session: GuideSession, node_id: str, lang: str) -> dict[str, Any]:
    """Checks for the method of ``node_id`` on its data, the Advisor's view and alternatives.

    Returns ``{message, checks}``; ``checks`` feeds the check card (and ``add`` is a change set that
    puts the check node on the canvas — offered, never applied here).
    """
    labels = _labels(session)
    node = session.node(node_id)
    ntype = str(node["type"])
    manifest = localized_manifest(session.registry.get(ntype), lang)
    method = str(manifest.get("name", ntype)).split(" (")[0]
    method_lc = method[:1].lower() + method[1:]
    wf = copy.deepcopy(session.workflow)
    params = dict(node.get("params") or {})
    check_type = CHECK_NODES.get(ntype)
    add: dict[str, Any] | None = None
    target = node_id
    if check_type:
        edge = _parent_edge(session, node_id)
        if edge is None:
            return {"message": _t(lang, "appr_failed", message="no input"), "checks": None}
        check_manifest = session.registry.get(check_type)
        keep = {p["id"] for p in check_manifest.parameters}
        check_params = {k: v for k, v in params.items() if k in keep}
        target = "__appropriateness"
        wf["nodes"].append({"id": target, "type": check_type, "params": check_params})
        wf["edges"].append(
            {"id": "e__appr", "source": edge["source"], "source_port": edge["source_port"], "target": target,
             "target_port": "table"}
        )  # fmt: skip
        pos = node.get("position") or {"x": 0, "y": 0}
        add = {
            "op": "add_node",
            "node": {
                "type": check_type,
                "params": check_params,
                "position": {"x": pos.get("x", 0), "y": pos.get("y", 0) + 220},
                "inputs": [
                    {"source": edge["source"], "source_port": edge["source_port"], "target_port": "table"}
                ],
            },
        }
    results = session.executor.run(Workflow.model_validate(wf), [target], language=lang)
    res = results.get(target)
    if res is None or res.status not in ("done", "cached"):
        message = ((res.error or {}).get("message") if res else "") or "—"
        return {"message": _t(lang, "appr_failed", message=message), "checks": None}
    report = next((v for v in res.outputs.values() if hasattr(v, "checks")), None)
    items = [c.to_dict() for c in (report.checks if report is not None else [])]
    counts = {s: sum(1 for c in items if c["status"] == s) for s in ("green", "amber", "red", "grey")}
    lines = [_t(lang, "appr_title", node=labels.get(node_id, node_id))]
    lines += [f"{MARK.get(c['status'], '·')} {c['label']} — {c['detail']}" for c in items]
    lines.append(_t(lang, "appr_counts", **counts))
    advisor = _advisor(session, node, wf, method_lc, lang)
    if advisor:
        lines.append(advisor)
    alternatives: list[dict[str, Any]] = []
    for c in items:
        if c["status"] in ("red", "amber"):
            for alt in ALTERNATIVES.get(c["id"], []):
                if alt["name"] not in [a["name"] for a in alternatives]:
                    alternatives.append(
                        {"name": alt["name"], "verified": alt["kb"] is not None, "available": alt["available"],
                         "because": c["id"]}
                    )  # fmt: skip
    if alternatives:
        tags = [
            f"{a['name']} ({_t(lang, 'verified') if a['verified'] else _t(lang, 'unverified')}"
            + (f", {_t(lang, 'available')})" if a["available"] else ")")
            for a in alternatives
        ]
        lines.append(_t(lang, "appr_alternatives", items="; ".join(tags)))
    lines.append(_t(lang, "appr_nothing") if add else _t(lang, "appr_unchanged"))
    card = {
        "node_id": node_id,
        "method": method,
        "title": report.title if report is not None else method,
        "answer": report.answer if report is not None else "",
        "items": items,
        "counts": counts,
        "advisor": advisor,
        "alternatives": alternatives,
        "add": add,
        "values": {k: v for k, v in (report.values if report is not None else {}).items()},
    }
    return {"message": "\n".join(lines), "checks": card}


def _advisor(session: GuideSession, node: dict[str, Any], wf: dict[str, Any], method: str, lang: str) -> str:
    from statflow_core.advisor.engine import recommend
    from statflow_core.advisor.plan import Plan

    params = node.get("params") or {}
    outcome = params.get("outcome")
    predictors = [p for p in params.get("predictors") or [] if p != outcome]
    if not outcome or not predictors or node["type"] != "stats.logistic_regression":
        return ""
    edge = _parent_edge(session, node["id"])
    if edge is None:
        return ""
    res = session.executor.run(Workflow.model_validate(wf), [edge["source"]]).get(edge["source"])
    df = _table(res)
    if df is None or outcome not in df.columns:
        return ""
    rec = recommend(
        Plan(goal="prediction", outcome=str(outcome), predictors=[str(p) for p in predictors]), df
    )
    option = next((o for o in rec.options if o.node == node["type"]), None)
    if option is not None:
        return _t(lang, "appr_advisor_ok", method=method, reason=option.reason.rstrip("."))
    reason = "; ".join(rec.problems) or ", ".join(o.name for o in rec.options)
    return _t(lang, "appr_advisor_no", method=method, reason=reason)


# --------------------------------------------------------------------------------------- troubleshooting
def troubleshoot(session: GuideSession, node_id: str, lang: str) -> dict[str, Any]:
    """The node's error and setting problems in plain words; resets of invalid settings as a proposal."""
    from statflow_core.nodes.validation import validate_params

    labels = _labels(session)
    results = session.executor.run(Workflow.model_validate(session.workflow), language=lang)
    res = results.get(node_id)
    label = labels.get(node_id, node_id)
    lines: list[str] = []
    if res is not None and res.status == "error":
        err = res.error or {}
        lines.append(_t(lang, "trouble_error", node=label, message=err.get("message", "")))
        if err.get("why"):
            lines.append(_t(lang, "trouble_why", why=err["why"]))
        if err.get("fix"):
            lines.append(_t(lang, "trouble_fix", fix=err["fix"]))
    elif res is not None and res.status == "skipped":
        failed = [
            labels.get(a, a)
            for a in _ancestors(session.workflow, {node_id}, direct=False)
            if results.get(a) is not None and results[a].status == "error"
        ]
        lines.append(_t(lang, "trouble_upstream", node=label, upstream=", ".join(failed) or "—"))
    else:
        lines.append(_t(lang, "trouble_ok", node=label))
        if res is not None and res.warnings:
            lines.append(_t(lang, "trouble_warnings", warnings="; ".join(res.warnings[:5])))
    node = session.node(node_id)
    manifest = session.registry.get(node["type"])
    problems = [i for i in validate_params(manifest, node.get("params") or {}) if i.severity == "error"]
    changes = []
    for issue in problems:
        param = issue.param
        spec = next((p for p in manifest.parameters if p["id"] == param), None)
        if spec is not None and "default" in spec and spec.get("default") not in ("", None, []):
            changes.append({"node_id": node_id, "param": param, "to": spec["default"]})
    if problems:
        lines.append(_t(lang, "trouble_settings", issues="; ".join(i.message for i in problems)))
    if changes:
        lines.append(_t(lang, "trouble_proposal"))
    return {"message": "\n".join(lines), "changes": changes}


def failing_nodes(session: GuideSession) -> list[str]:
    results = session.executor.run(Workflow.model_validate(session.workflow))
    return [nid for nid, r in results.items() if r.status == "error"]
