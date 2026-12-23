"""One research project (StatFlow Research): its persistent context and the stages it has reached.

Everything the research agent, the questionnaire designer and the document writer need lives here:
title, problematique, questions, objectives, hypotheses, variables, references, questionnaire, datasets,
analyses, documents and notes. Saved as JSON by :mod:`statflow_core.research.store`.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

KINDS = ("thesis", "dissertation", "article", "report")
STAGES = (
    "topic",
    "literature",
    "design",
    "hypotheses",
    "questionnaire",
    "data",
    "analysis",
    "interpretation",
    "writing",
    "document",
)
VARIABLE_ROLES = ("independent", "dependent", "control", "moderator")
MEASURES = ("scale", "ordinal", "nominal", "binary", "text")
ITEM_KINDS = ("choice", "likert", "rating", "open", "matrix")


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    out = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:50]
    return out or "research"


def _known(cls: type, data: dict[str, Any]) -> dict[str, Any]:
    names = set(getattr(cls, "__dataclass_fields__", {}))
    return {k: v for k, v in data.items() if k in names}


@dataclass
class Variable:
    name: str
    role: str = "independent"  # independent | dependent | control | moderator
    measure: str = "scale"  # scale | ordinal | nominal | binary | text
    definition: str = ""


@dataclass
class Reference:
    authors: str
    year: str = ""
    title: str = ""
    source: str = ""
    doi: str = ""
    verified: bool = False


@dataclass
class QuestionnaireItem:
    id: str
    text: str
    kind: str = "likert"  # choice | likert | rating | open | matrix
    options: list[str] = field(default_factory=list)
    required: bool = True
    condition: str = ""  # shown only when this expression about earlier answers is true


@dataclass
class ResearchProject:
    id: str
    title: str = ""
    kind: str = "thesis"  # thesis | dissertation | article | report
    language: str = "en"
    problematique: str = ""
    questions: list[str] = field(default_factory=list)
    objectives: list[str] = field(default_factory=list)
    hypotheses: list[str] = field(default_factory=list)
    variables: list[Variable] = field(default_factory=list)
    references: list[Reference] = field(default_factory=list)
    questionnaire: list[QuestionnaireItem] = field(default_factory=list)
    datasets: list[dict[str, Any]] = field(default_factory=list)  # {name, path, rows, columns, at}
    analyses: list[dict[str, Any]] = field(default_factory=list)  # {node, method, summary, at}
    documents: list[dict[str, Any]] = field(default_factory=list)  # {name, kind, path, at}
    notes: str = ""
    created_at: str = field(default_factory=now)
    updated_at: str = field(default_factory=now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ResearchProject:
        data = _known(cls, d)
        data["variables"] = [Variable(**_known(Variable, v)) for v in d.get("variables") or []]
        data["references"] = [Reference(**_known(Reference, r)) for r in d.get("references") or []]
        data["questionnaire"] = [
            QuestionnaireItem(**_known(QuestionnaireItem, q)) for q in d.get("questionnaire") or []
        ]
        return cls(**data)

    def stages(self) -> dict[str, bool]:
        """What the project already contains, stage by stage (the research lifecycle)."""
        return {
            "topic": bool(self.title and self.problematique),
            "literature": bool(self.references),
            "design": bool(self.variables),
            "hypotheses": bool(self.hypotheses),
            "questionnaire": bool(self.questionnaire),
            "data": bool(self.datasets),
            "analysis": bool(self.analyses),
            "interpretation": any(a.get("summary") for a in self.analyses),
            "writing": bool(self.notes or self.documents),
            "document": any(d.get("kind") == "final" for d in self.documents),
        }

    def next_stage(self) -> str | None:
        done = self.stages()
        return next((s for s in STAGES if not done[s]), None)
