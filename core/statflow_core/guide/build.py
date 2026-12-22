"""Build a whole workflow from a research goal (Stage 7 of the next phase).

From the user's sentence: the plan (advisor/plan), the Advisor's recommendation (ADR 0014), then a
change set with the analysis node and, when the method has one, its assumption-check node, each fed by the
data source already in the workflow. Nothing is applied here: the interface shows one diff card and the
user confirms it (one history step, undoable), as for every change set (ADR 0025). The Advisor still has
the final word on the method; a request it cannot map to a method is refused with what is missing.
"""

from __future__ import annotations

from typing import Any

from statflow_core.advisor.engine import recommend
from statflow_core.advisor.plan import plan_from_question
from statflow_core.guide import assist
from statflow_core.guide.changeset import ChangeSetValidator
from statflow_core.guide.tools import GuideSession, ToolError

MAX_NODES = 3

# short messages; the interface shows them in the answer of the turn
_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "built": "I propose: {nodes}. Review the changes below and apply them when you agree.",
        "none": "I could not find a method for this question. Say what you measure and what you compare "
        '(for example: "do students with tutoring get better grades?").',
        "unsupported": "The best method for this question ({method}) is not available in StatFlow yet.",
        "invalid": "The proposed workflow did not pass validation: {issues}",
        "check": "assumption checks",
    },
    "fr": {
        "built": "Je propose : {nodes}. Vérifiez les changements ci-dessous et appliquez-les quand vous êtes "
        "d'accord.",
        "none": "Je n'ai pas trouvé de méthode pour cette question. Dites ce que vous mesurez et ce que vous "
        "comparez (par exemple : « les étudiants qui suivent du tutorat ont-ils de meilleures notes ? »).",
        "unsupported": "La meilleure méthode pour cette question ({method}) n'est pas encore disponible "
        "dans StatFlow.",
        "invalid": "Le flux proposé n'a pas passé la validation : {issues}",
        "check": "vérifications d'hypothèses",
    },
    "ar": {
        "built": "أقترح: {nodes}. راجع التغييرات أدناه وطبّقها عندما توافق.",
        "none": "لم أجد طريقة مناسبة لهذا السؤال. قل ما تقيسه وما تقارنه "
        "(مثلا: «هل يتحصل الطلبة الذين يتلقون دعما على درجات أفضل؟»).",
        "unsupported": "أفضل طريقة لهذا السؤال ({method}) غير متوفرة بعد في StatFlow.",
        "invalid": "لم يجتز سير العمل المقترح التحقق: {issues}",
        "check": "فحوصات الافتراضات",
    },
}


def _t(lang: str, key: str, **kw: Any) -> str:
    text = _TEXT.get(lang, _TEXT["en"]).get(key) or _TEXT["en"][key]
    return text.format(**kw) if kw else text


def _node_name(session: GuideSession, node_type: str, lang: str) -> str:
    from statflow_core.nodes.i18n import localized_manifest

    manifest = session.registry.get(node_type)
    return str(localized_manifest(manifest, lang).get("name") or manifest.id)


def design(session: GuideSession, question: str, lang: str = "en") -> dict[str, Any]:
    """The proposed workflow (nodes and one validated change set) for a question; raises ToolError."""
    df, prof = session.table(), session.data_profile()
    plan = plan_from_question(question, prof) if question.strip() else session.plan
    if plan is None or not plan.goal:
        raise ToolError(_t(lang, "none"))
    rec = recommend(plan, df, prof)
    option = next((o for o in rec.options if o.recommended), rec.options[0] if rec.options else None)
    if option is None or not option.node:
        raise ToolError(_t(lang, "none") + (" " + " ".join(rec.problems) if rec.problems else ""))
    if option.node not in session.registry:
        raise ToolError(_t(lang, "unsupported", method=option.name))
    source = session.source_id
    source_port = "table"
    main: dict[str, Any] = {
        "id": f"{option.node.split('.')[-1]}_1",
        "type": option.node,
        "params": dict(option.params),
        "inputs": [
            {
                "source": source,
                "source_port": source_port,
                "target_port": session.registry.get(option.node).inputs[0]["id"],
            }
        ],
    }
    changes: list[dict[str, Any]] = [{"op": "add_node", "node": main}]
    check_type = assist.CHECK_NODES.get(option.node)
    check_node: dict[str, Any] | None = None
    if check_type and check_type in session.registry and check_type != option.node:
        manifest = session.registry.get(check_type)
        params = {}
        for p in manifest.parameters:
            value = getattr(plan, p["id"], None) if p["id"] != "predictors" else plan.predictors
            if value not in (None, "", []):
                params[p["id"]] = value
        check_node = {
            "id": f"{check_type.split('.')[-1]}_1",
            "type": check_type,
            "params": params,
            "inputs": [
                {"source": source, "source_port": source_port, "target_port": manifest.inputs[0]["id"]}
            ],
        }
        changes.append({"op": "add_node", "node": check_node})
    intent = f"Build a workflow: {question.strip()[:120]}"
    result = ChangeSetValidator(session.executor).validate(
        session.workflow, {"intent": intent, "changes": changes}, None
    )
    if not result["valid"] and check_node is not None:
        # the check node's settings come from the plan: if they do not fit, keep the analysis alone
        changes = changes[:1]
        check_node = None
        result = ChangeSetValidator(session.executor).validate(
            session.workflow, {"intent": intent, "changes": changes}, None
        )
    if not result["valid"]:
        issues = "; ".join(i["message"] for i in result.get("issues", []))
        raise ToolError(_t(lang, "invalid", issues=issues))
    names = [_node_name(session, main["type"], lang)]
    if check_node is not None:
        names.append(_node_name(session, check_node["type"], lang))
    summary = _t(lang, "built", nodes=" + ".join(names))
    session.change_set = {k: v for k, v in result.items() if k != "workflow"}
    return {
        "plan": plan.to_dict(),
        "method": option.id,
        "nodes": names,
        "summary": summary,
        "change_set": session.change_set,
    }
