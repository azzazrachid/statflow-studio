"""The parameter validation engine (ADR 0025).

One validator for every path that changes a node: the inspector (through ``POST /api/nodes/validate``), the
executor before it runs a node, the Flow Guide tools, the command parser and AI change sets. It collects all
issues instead of stopping at the first one, so the UI can mark every field at fault.

Issues carry a ``code`` and ``values`` so the UI can translate the message; ``message`` is the English text.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Any

import pandas as pd

if TYPE_CHECKING:
    from statflow_core.nodes.manifest import NodeManifest

LEVELS = ("essential", "standard", "advanced", "expert")
MAX_CODE_LEVELS = 12  # numeric columns with at most this many values can be used as groups (as in the UI)


@dataclass
class Issue:
    param: str
    # unknown · type · option · minimum · maximum · required · column_missing · column_kind · constraint
    code: str
    message: str
    severity: str = "error"  # error · warning
    values: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ColumnInfo:
    name: str
    kind: str  # numeric · categorical · datetime
    n_unique: int = 0


def columns_of(df: pd.DataFrame) -> dict[str, ColumnInfo]:
    from statflow_core.data.preview import column_kind

    out = {}
    for c in df.columns:
        s = df[c]
        kind = column_kind(s)
        # only numeric columns need the count (are they usable as group codes?); stop early when clearly many
        n = 0
        if kind == "numeric":
            head = s.iloc[:1000].nunique(dropna=True)
            n = int(head if head > MAX_CODE_LEVELS else s.nunique(dropna=True))
        out[str(c)] = ColumnInfo(str(c), kind, n)
    return out


def columns_from_preview(cols: list[dict[str, Any]]) -> dict[str, ColumnInfo]:
    """Preview column descriptions (name, kind, levels for small categories) as validation input."""
    return {c["name"]: ColumnInfo(c["name"], c["kind"], len(c.get("levels") or []) or 10_000) for c in cols}


def effective_level(spec: dict[str, Any]) -> str:
    """Manifest level with the v1 values mapped: beginner → essential, none → standard (ADR 0023)."""
    level = spec.get("level")
    if level == "beginner":
        return "essential"
    return level if level in LEVELS else "standard"


def effective_impact(spec: dict[str, Any], category: str) -> str:
    if spec.get("impact"):
        return str(spec["impact"])
    if category in ("io", "prep"):
        return "data"
    if category == "viz" and spec["type"] not in ("column", "columns", "level"):
        return "cosmetic"
    return "analytical"


def is_visible(spec: dict[str, Any], params: dict[str, Any]) -> bool:
    """Same rule as the inspector: every ``visible_if`` entry must match (a list means any of)."""
    for key, want in (spec.get("visible_if") or {}).items():
        have = params.get(key)
        wanted = [str(w) for w in want] if isinstance(want, list) else [str(want)]
        if str(have) not in wanted:
            return False
    return True


def coerce(spec: dict[str, Any], value: Any) -> Any:
    """Convert a value to the parameter's type; raises ValueError when impossible."""
    if value is None:
        return None
    ptype = spec["type"]
    if ptype == "integer":
        if isinstance(value, bool):
            raise ValueError
        if isinstance(value, float) and not value.is_integer():
            raise ValueError
        return int(value)
    if ptype == "number":
        if isinstance(value, bool):
            raise ValueError
        if (
            isinstance(value, str)
            and value.strip().endswith("%")
            and spec.get("unit") in ("fraction", "percent")
        ):
            number = float(value.strip()[:-1].replace(",", ".").strip())
            return number / 100.0 if spec["unit"] == "fraction" else number  # "25%" → 0.25 or 25
        if isinstance(value, str):
            value = value.strip().replace(",", ".") if value.count(",") == 1 and "." not in value else value
        return float(value)
    if ptype == "boolean":
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)
    if ptype == "columns":
        if isinstance(value, str):
            value = [v.strip() for v in value.split(",") if v.strip()]
        if not isinstance(value, list | tuple):
            raise ValueError
        return [str(v) for v in value]
    if ptype == "color":
        text = str(value).strip()
        if not (len(text) in (4, 7) and text.startswith("#")):
            raise ValueError
        int(text[1:], 16)
        return text.lower()
    return str(value)


def _label(spec: dict[str, Any]) -> str:
    return str(spec.get("label") or spec["id"])


def validate_params(
    manifest: NodeManifest,
    params: dict[str, Any] | None,
    columns: dict[str, dict[str, ColumnInfo]] | None = None,
) -> list[Issue]:
    """All problems with ``params``. ``columns`` (optional) maps an input port to its columns."""
    params = dict(params or {})
    specs = {p["id"]: p for p in manifest.parameters}
    issues: list[Issue] = []
    for pid in sorted(set(params) - set(specs)):
        issues.append(
            Issue(
                pid,
                "unknown",
                f"Unknown parameter '{pid}': {manifest.data['name']} v{manifest.version} does not define it.",
                values={"node": manifest.data["name"], "version": manifest.version},
            )
        )
    resolved: dict[str, Any] = {}
    for pid, spec in specs.items():
        raw = params.get(pid, spec.get("default"))
        try:
            resolved[pid] = coerce(spec, raw)
        except (TypeError, ValueError):
            resolved[pid] = spec.get("default")
            issues.append(
                Issue(
                    pid,
                    "type",
                    f"'{_label(spec)}' has an invalid value: {raw!r} (a {spec['type']} is expected).",
                    values={"label": _label(spec), "value": raw, "type": spec["type"]},
                )
            )
    for pid, spec in specs.items():
        if not is_visible(spec, resolved):
            continue  # hidden parameters are ignored by the node
        value, label = resolved[pid], _label(spec)
        if any(i.param == pid for i in issues):
            continue
        empty = value in (None, "") or (spec["type"] == "columns" and not value)
        if empty:
            if spec.get("required"):
                issues.append(Issue(pid, "required", f"'{label}' is required.", values={"label": label}))
            continue
        if spec["type"] == "enum" and spec.get("options") and value not in [str(o) for o in spec["options"]]:
            issues.append(
                Issue(
                    pid,
                    "option",
                    f"'{label}' must be one of {', '.join(map(str, spec['options']))} (got {value!r}).",
                    values={"label": label, "value": value, "options": spec["options"]},
                )
            )
        if spec["type"] in ("integer", "number"):
            lo, hi = spec.get("minimum"), spec.get("maximum")
            if lo is not None and value < lo:
                issues.append(
                    Issue(
                        pid,
                        "minimum",
                        f"'{label}' must be at least {lo} (got {value}).",
                        values={"label": label, "value": value, "minimum": lo},
                    )
                )
            if hi is not None and value > hi:
                issues.append(
                    Issue(
                        pid,
                        "maximum",
                        f"'{label}' must be at most {hi} (got {value}).",
                        values={"label": label, "value": value, "maximum": hi},
                    )
                )
        if spec["type"] in ("column", "columns") and columns is not None:
            available = columns.get(spec.get("from_input") or "", None)
            if available is not None:
                names = [value] if spec["type"] == "column" else list(value)
                issues.extend(_column_issues(pid, label, names, available, spec.get("column_kind") or "any"))
    issues.extend(_constraint_issues(manifest, resolved, specs))
    return issues


def _column_issues(
    pid: str, label: str, names: list[str], available: dict[str, ColumnInfo], kind: str
) -> list[Issue]:
    out = []
    for name in names:
        info = available.get(name)
        if info is None:
            out.append(
                Issue(
                    pid,
                    "column_missing",
                    f"'{label}': there is no column '{name}' in the data.",
                    values={"label": label, "column": name},
                )
            )
            continue
        ok = (
            kind == "any"
            or (kind == "numeric" and info.kind == "numeric")
            or (kind == "categorical" and info.kind == "categorical")
            or (kind == "categorical" and info.kind == "numeric" and info.n_unique <= MAX_CODE_LEVELS)
        )
        if not ok:
            want = "numeric" if kind == "numeric" else "categories (or a numeric code with few values)"
            out.append(
                Issue(
                    pid,
                    "column_kind",
                    f"'{label}': '{name}' is {info.kind}, but {want} is needed.",
                    values={"label": label, "column": name, "kind": info.kind, "expected": kind},
                )
            )
    return out


def _matches(value: Any, want: Any) -> bool:
    wanted = want if isinstance(want, list) else [want]
    return str(value) in [str(w) for w in wanted]


matches = _matches  # public name: the `when` test of constraints, also used by equivalence claims


def _constraint_issues(
    manifest: NodeManifest, resolved: dict[str, Any], specs: dict[str, dict[str, Any]]
) -> list[Issue]:
    out = []
    for rule in manifest.data.get("constraints") or []:
        if not all(_matches(resolved.get(k), v) for k, v in rule["when"].items()):
            continue
        for key, want in rule["require"].items():
            if key in specs and is_visible(specs[key], resolved) and not _matches(resolved.get(key), want):
                out.append(Issue(key, "constraint", rule["message"], values={"rule": rule}))
    return out
