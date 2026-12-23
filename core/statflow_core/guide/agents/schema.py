"""Messages agents exchange (ADR 0028): validated JSON, evidence that resolves, numbers that are grounded.

A model writes only the "content" fields; StatFlow sets ``role``, ``round`` and ``source``. A message that
fails validation is returned with its errors so the runner can ask once more, then drop it.
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from statflow_core.guide.grounding import validate as grounding_validate

RoleId = Literal[
    "data_analyst", "methodologist", "assumption_checker", "econometrician", "critical_reviewer", "moderator"
]
ROLE_IDS: tuple[str, ...] = (
    "data_analyst",
    "methodologist",
    "assumption_checker",
    "econometrician",
    "critical_reviewer",
    "moderator",
)
PLAN_FIELDS = ("goal", "design", "outcome", "group", "predictors", "first", "second", "time", "event")
Stance = Literal["propose", "support", "oppose", "inform"]


class Objection(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    severity: Literal["note", "warning", "blocker"] = "note"
    code: str | None = Field(
        default=None, max_length=40
    )  # rule id when it comes from a rule (causal_language)
    target: str | None = Field(default=None, max_length=80)  # the method or role it answers


class PlanChange(BaseModel):
    field: Literal["goal", "design", "outcome", "group", "predictors", "first", "second", "time", "event"]
    value: str | list[str]


class AgentMessage(BaseModel):
    role: RoleId
    round: int = Field(default=1, ge=1, le=3)
    source: Literal["rules", "model"] = "rules"
    stance: Stance = "inform"
    claim: str = Field(min_length=1, max_length=900)
    method: str | None = Field(default=None, max_length=80)  # knowledge-base method id or node type
    plan_changes: list[PlanChange] = Field(default_factory=list, max_length=6)
    evidence: list[str] = Field(default_factory=list, max_length=20)  # ledger references
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    objections: list[Objection] = Field(default_factory=list, max_length=8)
    adjusted: list[str] = Field(
        default_factory=list
    )  # what StatFlow changed when accepting it (never the model)

    @field_validator("confidence", mode="before")
    @classmethod
    def _percent(cls, v: Any) -> Any:
        # models often write 85 for 85 %: read it as a proportion (anything else outside 0–1 stays invalid)
        return v / 100 if isinstance(v, int | float) and 1 < v <= 100 else v

    @field_validator("method")
    @classmethod
    def _blank(cls, v: str | None) -> str | None:
        return v.strip() or None if isinstance(v, str) else v

    def texts(self) -> list[str]:
        return [self.claim, *(o.text for o in self.objections)]


# What a model fills in (StatFlow sets role, round and source).
MODEL_FIELDS = ("stance", "claim", "method", "plan_changes", "evidence", "confidence", "objections")


def model_schema() -> dict[str, Any]:
    schema = AgentMessage.model_json_schema()
    props = {k: v for k, v in schema["properties"].items() if k in MODEL_FIELDS}
    return {
        "type": "object",
        "properties": props,
        "required": ["stance", "claim", "evidence", "confidence"],
        "$defs": schema.get("$defs", {}),
        "additionalProperties": False,
    }


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_json(text: str) -> dict[str, Any] | None:
    """The first JSON object in a model reply (code fences and text around it are ignored)."""
    text = _FENCE.sub("", text.strip())
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    for i, ch in enumerate(text[start:], start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    value = json.loads(text[start : i + 1])
                except json.JSONDecodeError:
                    return None
                return value if isinstance(value, dict) else None
    return None


def check_message(
    raw: dict[str, Any] | str,
    *,
    role: str,
    round_: int,
    source: str,
    refs: set[str],
    allowed: set[float],
) -> tuple[AgentMessage | None, list[str]]:
    """Validate one message: schema, evidence references that exist, grounded numbers."""
    data = parse_json(raw) if isinstance(raw, str) else dict(raw)
    if data is None:
        return None, ["The reply is not a JSON object."]
    data = {k: v for k, v in data.items() if k in MODEL_FIELDS} | {
        "role": role,
        "round": round_,
        "source": source,
    }
    try:
        msg = AgentMessage.model_validate(data)
    except ValidationError as exc:
        return None, [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:6]]
    errors = []
    unknown = [r for r in msg.evidence if r not in refs]
    if unknown:
        errors.append(
            "Unknown evidence references (use only the refs listed in the facts): " + ", ".join(unknown[:5])
        )
    bad = sorted({n for t in msg.texts() for n in grounding_validate(t, allowed).ungrounded})
    if bad:
        errors.append("These numbers are not in the facts: " + ", ".join(bad[:8]))
    if errors:
        return None, errors
    for o in msg.objections:
        if o.code and ":" in o.code and o.code.split(":", 1)[0] in ("rule", "design"):
            msg.adjusted.append(f"objection code '{o.code}' read as '{o.code.split(':', 1)[1]}'")
            o.code = o.code.split(":", 1)[1]  # a fact reference used as a code: the same point as the fact
    cited = [r.removeprefix("kb:") for r in msg.evidence if r.startswith("kb:")]
    if msg.stance in ("propose", "support", "oppose") and not msg.method and len(cited) == 1:
        msg.method = cited[0]
        msg.adjusted.append(f"method taken from the one knowledge-base entry cited: {cited[0]}")
    if msg.stance in ("propose", "support"):
        for o in msg.objections:
            if o.severity == "blocker" and (o.target is None or o.target == msg.method):
                # proposing a method while saying it gives a wrong result is a caveat, not a veto
                o.severity = "warning"
                msg.adjusted.append("blocker recorded as a warning: the same message supports the method")
    if msg.stance in ("propose", "support", "oppose") and not msg.method and not msg.plan_changes:
        # a position without a method cannot count for consensus: keep the arguments, as information
        msg.adjusted.append(f"stance '{msg.stance}' recorded as 'inform': no method or plan change named")
        msg.stance = "inform"
    return msg, []
