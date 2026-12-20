"""References in assistant messages (brief §4.1): ``@node``, ``@node.column``, ``#node.result``, ``/command``
and natural phrases ("the histogram", "all charts", "upstream of the regression", "the node after cleaning").

Mentions resolve to stable node ids. A phrase that fits several nodes is never guessed: the resolution
lists the choices so the interface can ask.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from statflow_core.nodes.i18n import translation
from statflow_core.nodes.registry import NodeRegistry

COMMANDS = ("explain", "check-assumptions", "suggest-next", "fix-issues", "describe-data", "report", "undo")
COMMAND_ALIASES = {
    "check": "check-assumptions",
    "assumptions": "check-assumptions",
    "next": "suggest-next",
    "fix": "fix-issues",
    "describe": "describe-data",
    "issues": "fix-issues",
}

MENTION = re.compile(r"(?<![\w@#])([@#])(\"[^\"]+\"|[\w][\w.\-]*)", re.UNICODE)

# words that name groups of nodes; values are categories (prefixed "cat:") or node-type fragments
GROUPS: dict[str, list[str]] = {
    "chart": ["cat:viz"],
    "charts": ["cat:viz"],
    "plot": ["cat:viz"],
    "plots": ["cat:viz"],
    "graph": ["cat:viz"],
    "graphs": ["cat:viz"],
    "figure": ["cat:viz"],
    "figures": ["cat:viz"],
    "graphique": ["cat:viz"],
    "graphiques": ["cat:viz"],
    "رسم": ["cat:viz"],
    "الرسوم": ["cat:viz"],
    "regression": ["regression"],
    "regressions": ["regression"],
    "régression": ["regression"],
    "انحدار": ["regression"],
    "الانحدار": ["regression"],
    "cleaning": ["cat:prep"],
    "preparation": ["cat:prep"],
    "nettoyage": ["cat:prep"],
    "préparation": ["cat:prep"],
    "تنظيف": ["cat:prep"],
    "data": ["cat:io"],
    "reader": ["cat:io"],
    "file": ["cat:io"],
    "données": ["cat:io"],
    "test": ["cat:stats"],
    "tests": ["cat:stats"],
}
PLURALS = {"charts", "plots", "graphs", "figures", "graphiques", "الرسوم", "regressions", "tests", "nodes"}
ALL_WORDS = r"(?:all(?: the)?|every|each|tous les|toutes les|كل)"
ARTICLE = r"(?:the|this|that|le|la|l'|les|ce|cette)"
RELATIONS = {
    "upstream": r"(?:upstream of|en amont de|قبل كل)",
    "downstream": r"(?:downstream of|en aval de|بعد كل)",
    "after": r"(?:after|following|après|بعد)",
    "before": r"(?:before|preceding|avant|قبل)",
}


def norm(text: str) -> str:
    """Lower case, accents removed (Arabic kept), punctuation to spaces."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c) or "\u0600" <= c <= "\u06ff")
    return re.sub(r"[^\w']+", " ", text).strip()


def squash(text: str) -> str:
    return re.sub(r"[\W_]+", "", norm(text))


@dataclass
class NodeEntry:
    id: str
    type: str
    category: str
    label: str
    display: str
    names: list[str]  # names in every language, normalised
    columns: list[str]  # column values of its parameters (for "the histogram of age")

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "type": self.type, "label": self.display}


@dataclass
class Resolution:
    nodes: list[str] = field(default_factory=list)
    columns: list[dict[str, str]] = field(default_factory=list)
    results: list[str] = field(default_factory=list)
    command: str | None = None
    command_args: str = ""
    ambiguous: list[dict[str, Any]] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    explicit: bool = False  # at least one @/# mention
    text: str = ""  # the message without mentions and command

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": self.nodes,
            "columns": self.columns,
            "results": self.results,
            "command": self.command,
            "ambiguous": self.ambiguous,
            "unknown": self.unknown,
        }


def entries(workflow: dict[str, Any], registry: NodeRegistry) -> list[NodeEntry]:
    out: list[NodeEntry] = []
    for n in workflow.get("nodes", []):
        node_type = str(n.get("type", ""))
        names: list[str] = [node_type.split(".")[-1].replace("_", " ")]
        category, label = node_type.split(".")[0], ""
        cols: list[str] = []
        if node_type in registry:
            manifest = registry.get(node_type)
            category = str(manifest.data.get("category", category))
            label = str(manifest.data.get("name", ""))
            names.append(label)
            for lang in ("fr", "ar"):
                tr = translation(manifest, lang).get("name")
                if tr:
                    names.append(str(tr))
            params = n.get("params") or {}
            for spec in manifest.parameters:
                value = params.get(spec["id"])
                if spec["type"] == "column" and value:
                    cols.append(str(value))
                elif spec["type"] == "columns" and isinstance(value, list):
                    cols.extend(str(v) for v in value)
        own = str(n.get("label") or "").strip()
        if own:
            names.append(own)
        out.append(
            NodeEntry(
                n["id"], node_type, category, own or label or n["id"], "", [norm(x) for x in names if x], cols
            )
        )
    counts: dict[str, int] = {}
    for e in out:
        counts[e.label] = counts.get(e.label, 0) + 1
    for e in out:
        extra = e.columns[0] if e.columns else e.id
        e.display = f"{e.label} ({extra})" if counts[e.label] > 1 else e.label
    return out


def _by_token(token: str, nodes: list[NodeEntry]) -> list[NodeEntry]:
    token = token.strip('"')
    exact = [e for e in nodes if e.id == token]
    if exact:
        return exact
    key = squash(token)
    if not key:
        return []
    same = [e for e in nodes if key in {squash(x) for x in e.names} or key == squash(e.display)]
    if same:
        return same
    return [e for e in nodes if any(squash(x).startswith(key) for x in e.names)] if len(key) >= 4 else []


def _group_match(word: str, e: NodeEntry) -> bool:
    for want in GROUPS.get(word, []):
        if want.startswith("cat:") and e.category == want[4:]:
            return True
        if not want.startswith("cat:") and want in e.type:
            return True
    return False


def _ancestors(workflow: dict[str, Any], ids: set[str], direct: bool) -> set[str]:
    out: set[str] = set()
    frontier = set(ids)
    while frontier:
        nxt = {e["source"] for e in workflow.get("edges", []) if e["target"] in frontier} - out
        out |= nxt
        frontier = set() if direct else nxt
    return out - ids


def _descendants(workflow: dict[str, Any], ids: set[str], direct: bool) -> set[str]:
    out: set[str] = set()
    frontier = set(ids)
    while frontier:
        nxt = {e["target"] for e in workflow.get("edges", []) if e["source"] in frontier} - out
        out |= nxt
        frontier = set() if direct else nxt
    return out - ids


def _phrases(nodes: list[NodeEntry]) -> list[tuple[str, str]]:
    """(normalised phrase, kind): node names first (longest first), then group words."""
    found: dict[str, str] = {}
    for e in nodes:
        for name in e.names:
            if len(name) >= 3:
                found.setdefault(name, "name")
                if not name.endswith("s") and name.isascii():
                    found.setdefault(name + "s", "plural")  # "all histograms"
    for word in GROUPS:
        found.setdefault(norm(word), "group")
    return sorted(found.items(), key=lambda kv: -len(kv[0]))


def _natural(text: str, workflow: dict[str, Any], nodes: list[NodeEntry], res: Resolution) -> None:
    low = norm(text)
    taken: list[tuple[int, int]] = []
    order = [e.id for e in nodes]
    for phrase, kind in _phrases(nodes):
        for m in re.finditer(rf"(?<!\w){re.escape(phrase)}(?!\w)", low):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            before = low[: m.start()].rstrip()
            quant = re.search(rf"{ALL_WORDS}$", before)
            rel = next(
                (k for k, pat in RELATIONS.items() if re.search(rf"{pat}(?: {ARTICLE})?$", before)), None
            )
            article = (
                re.search(rf"(?:^|\s){ARTICLE}$", before) or before.endswith("l'") or phrase.startswith("ال")
            )
            if not (quant or rel or article):
                continue
            taken.append((m.start(), m.end()))
            if kind in ("name", "plural"):
                key = phrase[:-1] if kind == "plural" else phrase
                cands = [e for e in nodes if key in e.names]
            else:
                cands = [e for e in nodes if _group_match(phrase, e)]
            # "the histogram of age": keep the nodes whose variables the message names
            named = [
                e
                for e in cands
                if any(re.search(rf"(?<!\w){re.escape(norm(c))}(?!\w)", low) for c in e.columns)
            ]
            if named:
                cands = named
            if not cands:
                continue
            plural = bool(quant) or phrase in PLURALS or kind == "plural"
            if len(cands) > 1 and not plural and rel is None:
                res.ambiguous.append({"phrase": phrase, "choices": [c.to_dict() for c in cands]})
                continue
            ids = {c.id for c in cands}
            if rel is not None:
                # relative to a group ("after cleaning"): the nodes next to the group, outside it
                if rel == "upstream":
                    ids = _ancestors(workflow, ids, direct=False) - ids
                elif rel == "before":
                    ids = _ancestors(workflow, ids, direct=True) - ids
                elif rel == "downstream":
                    ids = _descendants(workflow, ids, direct=False) - ids
                else:
                    ids = _descendants(workflow, ids, direct=True) - ids
                if rel in ("after", "before") and len(ids) > 1 and not quant:
                    by_id = {e.id: e for e in nodes}
                    res.ambiguous.append(
                        {
                            "phrase": f"{rel} {phrase}",
                            "choices": [by_id[i].to_dict() for i in order if i in ids],
                        }
                    )
                    continue
            for i in order:
                if i in ids and i not in res.nodes:
                    res.nodes.append(i)


def resolve(text: str, workflow: dict[str, Any], registry: NodeRegistry) -> Resolution:
    nodes = entries(workflow, registry)
    res = Resolution()
    body = text.strip()
    cmd = re.match(r"^/([\w-]+)\s*", body)
    if cmd:
        name = cmd.group(1).lower()
        name = COMMAND_ALIASES.get(name, name)
        if name in COMMANDS:
            res.command = name
            body = body[cmd.end() :]
            res.command_args = body
    remaining: list[str] = []
    last = 0
    for m in MENTION.finditer(body):
        sigil, token = m.group(1), m.group(2)
        remaining.append(body[last : m.start()])
        last = m.end()
        res.explicit = True
        column = None
        found = _by_token(token, nodes)
        if not found and "." in token.strip('"'):
            head, _, tail = token.strip('"').rpartition(".")
            if sigil == "#" and tail in ("result", "results", "output"):
                found = _by_token(head, nodes)
            else:
                found = _by_token(head, nodes)
                column = tail if found else None
        if not found:
            res.unknown.append(sigil + token)
            continue
        if len(found) > 1:
            res.ambiguous.append(
                {"phrase": sigil + token.strip('"'), "choices": [e.to_dict() for e in found]}
            )
            continue
        nid = found[0].id
        if column is not None and len(found) == 1:
            res.columns.append({"node_id": nid, "column": column})
        elif sigil == "#":
            if nid not in res.results:
                res.results.append(nid)
        elif nid not in res.nodes:
            res.nodes.append(nid)
    remaining.append(body[last:])
    res.text = " ".join(" ".join(remaining).split())
    if not res.explicit:
        _natural(res.text, workflow, nodes, res)
    if res.results and not res.nodes and not res.command:
        res.command = "explain"  # "#ttest_1" alone, or "explain #ttest_1"
    return res


def candidates(phrase: str, workflow: dict[str, Any], registry: NodeRegistry) -> list[str]:
    """Every node a short phrase can mean ("cleaning", "the regression", "@hist_1"), in workflow order.

    Unlike :func:`resolve`, no article is needed and several matches are all returned: the caller
    (for example a path "between cleaning and regression") decides what to do with a group.
    """
    nodes = entries(workflow, registry)
    ids = [e.id for e in nodes]
    explicit = [m.group(2).strip('"') for m in MENTION.finditer(phrase) if m.group(1) == "@"]
    found = [i for i in ids if i in {x.split(".")[0] for x in explicit}]
    if found:
        return found
    low = norm(phrase)
    for p, kind in _phrases(nodes):
        if not re.search(rf"(?<!\w){re.escape(p)}(?!\w)", low):
            continue
        if kind in ("name", "plural"):
            key = p[:-1] if kind == "plural" else p
            cands = [e.id for e in nodes if key in e.names]
        else:
            cands = [e.id for e in nodes if _group_match(p, e)]
        if cands:
            return cands
    return []
