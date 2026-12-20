"""Node interaction in an assistant turn (brief §4): references, slash commands, the parser fast path.

``prepare`` runs before any model call. It returns an answer when no model is needed (an ambiguous
reference to ask about, a slash command, a command the parser understood completely) and otherwise sets
which nodes the model may change. Every change leaves as a validated change set; nothing is applied here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from statflow_core.graph import Workflow
from statflow_core.guide import assist
from statflow_core.guide.changeset import ChangeSetValidator
from statflow_core.guide.commands import parse
from statflow_core.guide.references import Resolution, candidates, entries, norm, resolve
from statflow_core.guide.tools import GuideSession, ToolError
from statflow_core.nodes.validation import validate_params

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "which": "Which one do you mean by “{phrase}”?",
        "unknown_ref": "I could not find {refs} in the workflow.",
        "proposed": "Here is the change. Check it and press Apply.",
        "invalid": "This change is not possible: {issues}",
        "not_understood": "I did not understand “{clauses}”. {node} has these settings: {settings}.",
        "no_node": "Select a node or mention it with @ first.",
        "no_result": "{node} has no result yet. Run it first.",
        "no_checks": "{node} has no assumption checks.",
        "undo": "Undoing the last change.",
        "report": "Opening the report.",
        "describe": "The data have {rows} rows and {cols} columns: {summary}.",
        "issues_none": "No settings problems found.",
        "issues_fix": "{n} settings are not valid. The proposal resets them to their defaults.",
        "issues_other": "Problems that need you: {issues}.",
        "next_none": "Nothing to add: run the workflow or ask a question about your data.",
        "next": "Possible next steps: {steps}.",
        "step_describe": "describe the data",
        "step_question": "ask a question about your data to choose an analysis",
        "step_run": "run the nodes that have not run",
        "step_explain": "explain the result of {node}",
    },
    "fr": {
        "which": "Lequel voulez-vous dire par « {phrase} » ?",
        "unknown_ref": "Je ne trouve pas {refs} dans le flux.",
        "proposed": "Voici la modification. Vérifiez-la puis appuyez sur Appliquer.",
        "invalid": "Cette modification n'est pas possible : {issues}",
        "not_understood": "Je n'ai pas compris « {clauses} ». {node} a ces réglages : {settings}.",
        "no_node": "Sélectionnez d'abord un nœud ou mentionnez-le avec @.",
        "no_result": "{node} n'a pas encore de résultat. Exécutez-le d'abord.",
        "no_checks": "{node} n'a pas de vérification des conditions.",
        "undo": "J'annule la dernière modification.",
        "report": "J'ouvre le rapport.",
        "describe": "Les données ont {rows} lignes et {cols} colonnes : {summary}.",
        "issues_none": "Aucun problème de réglage.",
        "issues_fix": "{n} réglages ne sont pas valides. La proposition les remet à leur valeur par défaut.",
        "issues_other": "Problèmes à régler par vous : {issues}.",
        "next_none": "Rien à ajouter : exécutez le flux ou posez une question sur vos données.",
        "next": "Étapes possibles : {steps}.",
        "step_describe": "décrire les données",
        "step_question": "poser une question sur vos données pour choisir une analyse",
        "step_run": "exécuter les nœuds qui n'ont pas tourné",
        "step_explain": "expliquer le résultat de {node}",
    },
    "ar": {
        "which": "أيّها تقصد بـ «{phrase}»؟",
        "unknown_ref": "لم أجد {refs} في سير العمل.",
        "proposed": "هذا هو التغيير. راجعه ثم اضغط تطبيق.",
        "invalid": "هذا التغيير غير ممكن: {issues}",
        "not_understood": "لم أفهم «{clauses}». إعدادات {node} هي: {settings}.",
        "no_node": "اختر عقدة أو اذكرها بـ @ أولاً.",
        "no_result": "لا توجد نتيجة لـ {node} بعد. شغّلها أولاً.",
        "no_checks": "لا توجد فحوص للشروط في {node}.",
        "undo": "أتراجع عن آخر تغيير.",
        "report": "أفتح التقرير.",
        "describe": "في البيانات {rows} صفاً و{cols} عموداً: {summary}.",
        "issues_none": "لا توجد مشكلات في الإعدادات.",
        "issues_fix": "{n} من الإعدادات غير صالحة. يعيدها الاقتراح إلى قيمها الافتراضية.",
        "issues_other": "مشكلات تحتاج إليك: {issues}.",
        "next_none": "لا شيء يُضاف: شغّل سير العمل أو اطرح سؤالاً عن بياناتك.",
        "next": "خطوات ممكنة: {steps}.",
        "step_describe": "وصف البيانات",
        "step_question": "طرح سؤال عن بياناتك لاختيار تحليل",
        "step_run": "تشغيل العقد التي لم تُشغَّل",
        "step_explain": "شرح نتيجة {node}",
    },
}
REMOVE = re.compile(
    r"^(?:please )?(?:remove|delete|drop|supprime|supprimer|supprimez|enleve|enlever|احذف|حذف|أزل)"
    r"(?: (?:the|this|that) (?:node|step)| it| le noeud| ce noeud| l'etape| العقدة)?$"
)
CHECK_MARK = {"green": "✓", "amber": "!", "red": "✗"}


def _t(lang: str, key: str, **kw: Any) -> str:
    return TEXT.get(lang, TEXT["en"])[key].format(**kw)


@dataclass
class Prepared:
    resolution: Resolution
    message: str | None = None  # set: answer without a model
    change_set: dict[str, Any] | None = None
    clarify: dict[str, Any] | None = None
    command: str | None = None
    unparsed: list[str] = field(default_factory=list)
    question: str | None = None  # rewritten question for the model (slash commands)
    actor: str = "ai"
    checks: dict[str, Any] | None = None  # appropriateness card (Stage 6)
    warning: str | None = None  # p_hacking | multiple_tests | causal

    def extra(self) -> dict[str, Any]:
        return {
            "references": self.resolution.to_dict(),
            "change_set": self.change_set,
            "clarify": self.clarify,
            "command": self.command,
            "unparsed": self.unparsed,
            "checks": self.checks,
            "warning": self.warning,
        }


def _labels(session: GuideSession) -> dict[str, str]:
    return {e.id: e.display for e in entries(session.workflow, session.registry)}


def _columns(session: GuideSession, node_id: str) -> list[str]:
    from statflow_core.graph.propagation import input_columns

    try:
        ports = input_columns(session.executor, Workflow.model_validate(session.workflow), node_id)
    except Exception:
        return []
    return [c["name"] for cols in ports.values() if cols for c in cols]


def extend_suggestion(session: GuideSession, change_set: dict[str, Any]) -> dict[str, Any] | None:
    """Ask before extending ("Apply the same colour to the 3 other charts?"): same-type nodes, same values."""
    changed = {c["node_id"] for c in change_set.get("changes", []) if c.get("op", "set") == "set"}
    cosmetic = [
        c for c in change_set.get("changes", []) if c.get("impact") == "cosmetic" and not c.get("implied")
    ]
    if not cosmetic:
        return None
    types = {n["id"]: n["type"] for n in session.workflow["nodes"]}
    proposals: list[dict[str, Any]] = []
    others: list[str] = []
    for n in session.workflow["nodes"]:
        if n["id"] in changed:
            continue
        for c in cosmetic:
            if types.get(c["node_id"]) != n["type"]:
                continue
            spec = next(p for p in session.registry.get(n["type"]).parameters if p["id"] == c["param"])
            current = (n.get("params") or {}).get(c["param"], spec.get("default"))
            if current != c["to"]:
                proposals.append({"node_id": n["id"], "param": c["param"], "to": c["to"]})
                if n["id"] not in others:
                    others.append(n["id"])
    return {"nodes": others, "changes": proposals} if proposals else None


def _validated(
    session: GuideSession, changes: list[dict[str, Any]], intent: str, actor: str
) -> dict[str, Any]:
    result = ChangeSetValidator(session.executor).validate(
        session.workflow, {"intent": intent, "changes": changes}, session.allowed_nodes
    )
    out = {k: v for k, v in result.items() if k != "workflow"}
    out["actor"] = actor
    out["extend"] = extend_suggestion(session, out) if out["valid"] else None
    return out


def _issue_text(change_set: dict[str, Any]) -> str:
    return "; ".join(i["message"] for i in change_set["issues"])


def _settings_hint(session: GuideSession, node_id: str) -> str:
    node = session.node(node_id)
    manifest = session.registry.get(node["type"])
    names = [str(p.get("label") or p["id"]) for p in manifest.parameters if p.get("level") != "expert"]
    return ", ".join(names[:12])


def prepare(
    session: GuideSession,
    question: str,
    lang: str,
    *,
    context_node: str | None = None,
    has_model: bool = True,
    use_parser: bool = True,
) -> Prepared:
    """``use_parser=False`` sends edits to the model even when the parser understands them (evaluation)."""
    res = resolve(question, session.workflow, session.registry)
    prep = Prepared(res)
    labels = _labels(session)
    targets = list(res.nodes)
    if (
        not targets
        and not res.explicit
        and context_node
        and any(n["id"] == context_node for n in session.workflow["nodes"])
    ):
        targets = [context_node]  # "bins 30" with the histogram selected
    session.allowed_nodes = set(targets) | ({context_node} if context_node and res.nodes else set()) or None

    # statistical assistance first: a misleading request is answered with a warning, never an action
    warned = assist.unsound(session, question, lang)
    if warned is not None:
        prep.warning, prep.message = warned
        return prep
    if assist.BETWEEN.search(question.strip()) and not res.command:
        text = assist.path(session, question, lang)
        if text is not None:
            prep.message = text
            return prep
    low = norm(question)
    if (assist.APPROPRIATE.search(low) or assist.TROUBLE.search(low)) and not res.command:
        done = _assistance(session, prep, question, lang, targets, labels)
        if done is not None:
            return done

    if res.ambiguous:
        first = res.ambiguous[0]
        prep.clarify = first
        prep.message = _t(lang, "which", phrase=first["phrase"])
        return prep
    if res.unknown and not res.nodes and not res.results:
        prep.message = _t(lang, "unknown_ref", refs=", ".join(res.unknown))
        return prep
    if res.command:
        return _command(session, prep, lang, targets + res.results, labels, has_model)

    if not use_parser and has_model:
        return prep
    if res.nodes and REMOVE.match(norm(res.text)):
        changes = [{"op": "remove_node", "node_id": nid} for nid in res.nodes]
        change_set = _validated(session, changes, question, "parser")
        prep.actor = "parser"
        prep.change_set = change_set if change_set["valid"] else None
        prep.message = (
            _t(lang, "proposed")
            if change_set["valid"]
            else _t(lang, "invalid", issues=_issue_text(change_set))
        )
        return prep
    if targets and not res.text.rstrip().endswith("?"):
        manifests = {
            nid: session.registry.get(session.node(nid)["type"])
            for nid in targets
            if session.node(nid)["type"] in session.registry
        }
        params = {n["id"]: n.get("params") or {} for n in session.workflow["nodes"]}
        parsed = parse(res.text, manifests, params, {nid: _columns(session, nid) for nid in manifests})
        if parsed.complete:
            change_set = _validated(session, parsed.changes, question, "parser")
            prep.actor = "parser"
            if change_set["valid"]:
                prep.change_set = change_set
                prep.message = _t(lang, "proposed")
            else:
                prep.message = _t(lang, "invalid", issues=_issue_text(change_set))
            return prep
        prep.unparsed = parsed.unparsed
        if not has_model and res.text.strip() and (res.nodes or res.explicit):
            node = targets[0]
            prep.message = _t(
                lang,
                "not_understood",
                clauses="; ".join(parsed.unparsed) or res.text,
                node=labels.get(node, node),
                settings=_settings_hint(session, node),
            )
    return prep


def _assistance(
    session: GuideSession,
    prep: Prepared,
    question: str,
    lang: str,
    targets: list[str],
    labels: dict[str, str],
) -> Prepared | None:
    """ "Is logistic regression appropriate?" and "why is my regression failing?" (brief §4.5, §7)."""
    low = norm(question)
    kind = assist.method_type(question)
    trouble = bool(assist.TROUBLE.search(low)) and not assist.APPROPRIATE.search(low)
    # any referenced node can fail; appropriateness is about analyses
    nodes = [
        t for t in targets if trouble or session._category(session.node(t)["type"]) in ("stats", "survey")
    ]
    if not nodes and kind:
        nodes = assist.method_nodes(session, kind)
    if not nodes:  # "my regression", "the test": group words
        nodes = [
            i
            for i in candidates(question, session.workflow, session.registry)
            if session._category(session.node(i)["type"]) in ("stats", "survey")
        ]
    if trouble and not nodes:
        nodes = assist.failing_nodes(session)
        if not nodes:
            prep.message = assist._t(lang, "trouble_none")
            return prep
    if not nodes:
        if kind:
            manifest = session.registry.get(kind) if kind in session.registry else None
            name = str(manifest.data.get("name", kind)) if manifest else kind.split(".")[-1].replace("_", " ")
            prep.message = assist._t(lang, "appr_no_node", method=name.split(" (")[0])
        else:
            prep.message = assist._t(lang, "appr_which")
        return prep
    if len(nodes) > 1:
        by_id = {e.id: e for e in entries(session.workflow, session.registry)}
        prep.clarify = {
            "phrase": question.strip()[:60],
            "choices": [by_id[i].to_dict() for i in nodes if i in by_id],
        }
        prep.message = _t(lang, "which", phrase=prep.clarify["phrase"])
        return prep
    node_id = nodes[0]
    session.allowed_nodes = {node_id}
    if trouble:
        out = assist.troubleshoot(session, node_id, lang)
        prep.message = out["message"]
        if out["changes"]:
            change_set = _validated(session, out["changes"], question, "ai")
            prep.change_set = change_set if change_set["valid"] else None
        return prep
    out = assist.appropriateness(session, node_id, lang)
    prep.message = out["message"]
    prep.checks = out["checks"]
    if prep.checks and prep.checks.get("add"):
        offer = _validated(session, [prep.checks["add"]], question, "ai")
        prep.checks["add"] = offer if offer["valid"] else None
    return prep


def _result_node(session: GuideSession, ids: list[str]) -> str | None:
    analysis = [
        i for i in ids if session._category(session.node(i)["type"]) in ("stats", "survey", "explore")
    ]
    pick = analysis or ids
    return pick[0] if pick else None


def _command(
    session: GuideSession,
    prep: Prepared,
    lang: str,
    ids: list[str],
    labels: dict[str, str],
    has_model: bool,
) -> Prepared:
    cmd = prep.resolution.command or ""
    prep.command = cmd
    if cmd in ("undo", "report"):
        prep.message = _t(lang, cmd)
        return prep
    if cmd == "describe-data":
        try:
            prof = session.data_profile()
        except ToolError as exc:
            prep.message = str(exc)
            return prep
        summary = ", ".join(f"{c.name} ({c.measure})" for c in prof.columns[:12])
        prep.message = _t(lang, "describe", rows=prof.n_rows, cols=len(prof.columns), summary=summary)
        return prep
    if cmd == "fix-issues":
        return _fix_issues(session, prep, lang, labels)
    if cmd == "suggest-next":
        return _suggest_next(session, prep, lang, labels)
    node = _result_node(session, ids)
    if node is None:
        prep.message = _t(lang, "no_node")
        return prep
    session.results = session.executor.run(Workflow.model_validate(session.workflow), [node], language=lang)
    try:
        out = session.tool_explain_result(node, "standard")
    except ToolError:
        prep.message = _t(lang, "no_result", node=labels.get(node, node))
        return prep
    if cmd == "check-assumptions":
        checks = out.get("checks") or []
        if not checks:
            prep.message = _t(lang, "no_checks", node=labels.get(node, node))
            return prep
        prep.message = "\n".join(
            f"{CHECK_MARK.get(c.get('status', ''), '•')} {c.get('label', '')}: {c.get('detail', '')}"
            for c in checks
        )
        return prep
    # /explain: the node's own sentences without a model; with a model, a grounded explanation
    if has_model:
        safe = re.sub(r"[^\w.-]", "", node)
        prep.question = f"Explain the result of node {safe} for me."
        session.allowed_nodes = set()
        return prep
    prep.message = " ".join(x for x in (out.get("answer"), out.get("explanation")) if x)
    return prep


def _fix_issues(session: GuideSession, prep: Prepared, lang: str, labels: dict[str, str]) -> Prepared:
    resets: list[dict[str, Any]] = []
    other: list[str] = []
    for n in session.workflow["nodes"]:
        if n["type"] not in session.registry:
            continue
        manifest = session.registry.get(n["type"])
        specs = {p["id"]: p for p in manifest.parameters}
        for issue in validate_params(manifest, n.get("params") or {}):
            if issue.severity != "error":
                continue
            spec = specs.get(issue.param)
            have = (n.get("params") or {}).get(issue.param)
            if spec is not None and have is not None and have != spec.get("default"):
                resets.append({"node_id": n["id"], "param": issue.param, "to": spec.get("default")})
            else:
                other.append(f"{labels.get(n['id'], n['id'])}: {issue.message}")
    if not resets and not other:
        prep.message = _t(lang, "issues_none")
        return prep
    parts = []
    if resets:
        session.allowed_nodes = {c["node_id"] for c in resets}
        change_set = _validated(session, resets, "/fix-issues", "parser")
        prep.actor = "parser"
        if change_set["valid"]:
            prep.change_set = change_set
            parts.append(_t(lang, "issues_fix", n=len(resets)))
        else:
            other.append(_issue_text(change_set))
    if other:
        parts.append(_t(lang, "issues_other", issues="; ".join(other[:6])))
    prep.message = " ".join(parts)
    return prep


def _suggest_next(session: GuideSession, prep: Prepared, lang: str, labels: dict[str, str]) -> Prepared:
    steps: list[str] = []
    cats = [session._category(n["type"]) for n in session.workflow["nodes"]]
    if session.workflow["nodes"]:
        results = session.executor.run(Workflow.model_validate(session.workflow), language=lang)
        session.results, session.ran = results, True
        if any(r.status == "pending" for r in results.values()):
            steps.append(_t(lang, "step_run"))
        for p in session.pitfalls()[:3]:
            steps.append(str(p.get("label") or ""))
        done = [
            n["id"]
            for n in session.workflow["nodes"]
            if session._category(n["type"]) in ("stats", "survey")
            and getattr(results.get(n["id"]), "status", "") in ("done", "cached")
        ]
        for nid in done[:2]:
            steps.append(_t(lang, "step_explain", node=labels.get(nid, nid)))
    if cats and "explore" not in cats and any(c in ("io", "prep") for c in cats):
        steps.append(_t(lang, "step_describe"))
    if cats and not any(c in ("stats", "survey") for c in cats):
        steps.append(_t(lang, "step_question"))
    steps = [s for s in steps if s]
    prep.message = _t(lang, "next", steps="; ".join(steps)) if steps else _t(lang, "next_none")
    return prep
