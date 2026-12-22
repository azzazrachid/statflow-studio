"""Export a workflow as an R script, a Python script or a Quarto document (ADR 0016).

Each node's manifest has ``code_template.python`` / ``code_template.r``: Jinja templates that receive the
node's resolved parameters plus ``inp`` (the variable holding the first input table), ``inputs`` (port →
variable), ``input_vars`` (variables of all connected inputs, in port order) and ``out`` (the variable the
node must assign). Statistical nodes also assign ``<out>_p`` (their main p-value), which the
multiple-testing node uses. A few nodes need values worked out from their parameters (parsed recode rules,
detected CSV settings…); ``HOOKS`` computes them with the node's own parsing code, so the script does
exactly what StatFlow did.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

from jinja2.sandbox import SandboxedEnvironment

from statflow_core import __version__
from statflow_core.codegen.expr import UnsupportedExpression, to_python, to_r
from statflow_core.graph.executor import resolve_file, topological_order
from statflow_core.graph.model import Workflow
from statflow_core.nodes.registry import NodeRegistry, get_registry

LANGUAGES = ("python", "r", "quarto")
R_NAME = re.compile(r"^[A-Za-z.][A-Za-z0-9._]*$")
PY_IMPORTS = [
    "import math",
    "import sqlite3",
    "",
    "import matplotlib.pyplot as plt",
    "import numpy as np",
    "import pandas as pd",
    "from scipy import stats",
]
R_ENCODING = {
    "utf-8-sig": "UTF-8-BOM",
    "utf-8": "UTF-8",
    "cp1252": "CP1252",
    "cp1256": "CP1256",
    "latin-1": "latin1",
}


# ----------------------------------------------------------------------------- literals
def py_literal(value: Any) -> str:
    if isinstance(value, bool) or value is None:
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, float) and math.isnan(value):
        return "np.nan"
    if isinstance(value, list | tuple):
        return "[" + ", ".join(py_literal(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{py_literal(k)}: {py_literal(v)}" for k, v in value.items()) + "}"
    return repr(value)


def r_literal(value: Any) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if value is None:
        return "NULL"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, float) and math.isnan(value):
        return "NA"
    if isinstance(value, list | tuple):
        return "c(" + ", ".join(r_literal(v) for v in value) + ")"
    if isinstance(value, dict):
        return (
            "c("
            + ", ".join(
                f"{json.dumps(str(k), ensure_ascii=False)} = {r_literal(v)}" for k, v in value.items()
            )
            + ")"
        )
    return repr(value)


def r_backtick(name: str) -> str:
    """A column name usable in an R formula."""
    return name if R_NAME.match(name) else "`" + name.replace("`", "\\`") + "`"


def py_formula_name(name: str) -> str:
    return f"Q({json.dumps(name, ensure_ascii=False)})"


_env = SandboxedEnvironment(
    trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=False, autoescape=False
)
_env.filters["py"] = py_literal
_env.filters["r"] = r_literal
_env.filters["bt"] = r_backtick
_env.filters["pyexpr"] = lambda expr, table: to_python(expr, table)
_env.filters["rexpr"] = lambda expr, table: to_r(expr, table)


# ----------------------------------------------------------------------------- hooks
def _read_csv(params: dict[str, Any], m: Any) -> dict[str, Any]:
    from statflow_core.data.io import detect_delimiter, detect_encoding, read_text_sample

    path = resolve_file(params["path"])
    enc = params["encoding"] if params["encoding"] != "auto" else None
    sep = params["delimiter"] if params["delimiter"] != "auto" else None
    if path.is_file():
        enc = enc or detect_encoding(path)
        sep = sep or detect_delimiter(read_text_sample(path, enc))
    enc, sep = enc or "utf-8-sig", sep or ","
    return {"csv_encoding": enc, "csv_encoding_r": R_ENCODING.get(enc, enc), "csv_sep": sep}


def _read_survey(params: dict[str, Any], m: Any) -> dict[str, Any]:
    path = resolve_file(params["path"])
    ctx = _read_csv({"path": params["path"], "encoding": "auto", "delimiter": "auto"}, m)
    ctx["excel"] = path.suffix.lower() in (".xlsx", ".xlsm", ".xls")
    if not path.is_file():
        return {**ctx, "plan": None}
    mod = m.module()
    plan = mod.plan_import(mod.read_any(path), params)
    return {**ctx, "plan": plan}


def _read_parquet(params: dict[str, Any], m: Any) -> dict[str, Any]:
    return {"column_list": [c.strip() for c in str(params.get("columns") or "").split(",") if c.strip()]}


def _read_sqlite(params: dict[str, Any], m: Any) -> dict[str, Any]:
    sql = params.get("query") or f'SELECT * FROM "{params.get("table") or ""}"'
    return {"sql": sql}


def _recode(params: dict[str, Any], m: Any) -> dict[str, Any]:
    rules = m.module().parse_rules(params["rules"])
    py_conds, r_conds = [], []
    for rule in rules:
        py, r = [], []
        for v in rule.values:
            if isinstance(v, float) and math.isnan(v):
                py.append("_s.isna()")
                r.append("is.na(.s)")
            elif isinstance(v, int | float):
                py.append(f"(_num == {v!r}).fillna(False)")
                r.append(f"(!is.na(.num) & .num == {v!r})")
            else:
                py.append(f"(_txt == {py_literal(str(v))}).fillna(False)")
                r.append(f"(!is.na(.txt) & .txt == {r_literal(str(v))})")
        for lo, hi in rule.ranges:
            lo_s, hi_s = (
                ("-np.inf" if lo == -math.inf else repr(lo)),
                ("np.inf" if hi == math.inf else repr(hi)),
            )
            py.append(f"((_num >= {lo_s}) & (_num <= {hi_s})).fillna(False)")
            r_lo, r_hi = ("-Inf" if lo == -math.inf else repr(lo)), ("Inf" if hi == math.inf else repr(hi))
            r.append(f"(!is.na(.num) & .num >= {r_lo} & .num <= {r_hi})")
        py_conds.append(" | ".join(py) if py else "pd.Series(False, index=_s.index)")
        r_conds.append(" | ".join(r) if r else "rep(FALSE, length(.s))")
    return {
        "rules": [
            {"target": r.target, "is_else": r.is_else, "py": p, "r": q}
            for r, p, q in zip(rules, py_conds, r_conds, strict=True)
        ]
    }


def _select(params: dict[str, Any], m: Any) -> dict[str, Any]:
    return {"rename_map": m.module().parse_pairs(params["rename"], "old name = new name")}


def _missing(params: dict[str, Any], m: Any) -> dict[str, Any]:
    codes = m.module()._codes(params["codes"])
    return {
        "num_codes": [v for v in codes if isinstance(v, float)],
        "text_codes": [v for v in codes if isinstance(v, str)],
    }


def _convert(params: dict[str, Any], m: Any) -> dict[str, Any]:
    return {"order_list": [o.strip() for o in str(params.get("order") or "").split(",") if o.strip()]}


def _scale(params: dict[str, Any], m: Any) -> dict[str, Any]:
    return {"need": math.ceil(float(params["min_answered"]) * len(params["items"] or []) - 1e-9)}


def _model(params: dict[str, Any], m: Any) -> dict[str, Any]:
    cats = set(params.get("categorical") or [])
    preds = list(params.get("predictors") or [])
    py_terms = [f"C({py_formula_name(p)})" if p in cats else py_formula_name(p) for p in preds]
    r_terms = [f"factor({r_backtick(p)})" if p in cats else r_backtick(p) for p in preds]
    return {"py_rhs": " + ".join(py_terms) or "1", "r_rhs": " + ".join(r_terms) or "1"}


HOOKS: dict[str, Callable[[dict[str, Any], Any], dict[str, Any]]] = {
    "io.read_csv": _read_csv,
    "io.read_parquet": _read_parquet,
    "io.read_sqlite": _read_sqlite,
    "survey.read_survey": _read_survey,
    "prep.recode": _recode,
    "prep.select_columns": _select,
    "prep.missing_values": _missing,
    "prep.convert_types": _convert,
    "survey.scale_score": _scale,
    "stats.linear_regression": _model,
    "stats.logistic_regression": _model,
    "stats.decision_tree": _model,
    "stats.survival": _model,
}


# ----------------------------------------------------------------------------- export
def _var(node_type: str, index: int) -> str:
    return re.sub(r"\W", "_", node_type.split(".", 1)[1]) + f"_{index}"


def _comment(lang: str, text: str) -> str:
    prefix = "# "
    return "\n".join(prefix + line if line else "#" for line in text.splitlines())


@cache
def _compiled(template: str) -> Any:
    """Compiled templates are reused: the code inspector renders each one many times."""
    return _env.from_string(template)


def _paths(params: dict[str, Any], relative: bool = False) -> dict[str, Any]:
    out = dict(params)
    if isinstance(out.get("path"), str) and out["path"]:
        resolved = resolve_file(out["path"])
        # a standalone script reads its data from its own folder (relative path), not from this computer
        out["path"] = resolved.name if relative else str(resolved)
    return out


def node_code(
    lang: str,
    node: Any,
    manifest: Any,
    variables: dict[str, str],
    inputs: dict[str, str],
    relative: bool = False,
) -> str:
    """The code of one node, or a comment saying why there is none."""
    template = (manifest.data.get("code_template") or {}).get(lang)
    if not template:
        return _comment(
            lang,
            f"{manifest.data['name']}: no {lang.upper() if lang == 'r' else 'Python'} code is "
            "available for this step yet.",
        )
    params = _paths(manifest.resolve_params(node.params), relative)
    ports = [p["id"] for p in manifest.inputs]
    context: dict[str, Any] = {
        **params,
        "params": params,
        "inp": inputs.get(ports[0], "") if ports else "",
        "inputs": inputs,
        "input_vars": [inputs[p] for p in ports if p in inputs],
        "out": variables[node.id],
    }
    hook = HOOKS.get(manifest.id)
    if hook is not None:
        context.update(hook(params, manifest))
    try:
        return _compiled(template).render(**context).strip()
    except UnsupportedExpression as exc:
        return _comment(lang, f"{manifest.data['name']}: {exc}; this step could not be translated.")


def export(
    workflow: Workflow | dict[str, Any],
    lang: str,
    *,
    title: str = "StatFlow analysis",
    registry: NodeRegistry | None = None,
    quarto_engine: str = "python",
    upto: str | None = None,
    standalone: bool = False,
) -> str:
    """The workflow as a script. ``upto``: only that node and the steps it depends on. ``standalone``: data
    files are read from the script's folder, random seeds are set at the top, and the script ends with the
    package versions it ran with (brief §6.2)."""
    if lang not in LANGUAGES:
        raise ValueError(f"Unknown language '{lang}'")
    from statflow_core.project.migrations import migrate_workflow

    wf = workflow if isinstance(workflow, Workflow) else Workflow.model_validate(workflow)
    registry = registry or get_registry()
    wf, _ = migrate_workflow(wf, registry)  # export what the current nodes run (ADR 0023)
    if upto is not None:
        wf = _ancestors(wf, upto)
    order = topological_order(wf)
    nodes = {n.id: n for n in wf.nodes}
    variables = {nid: _var(nodes[nid].type, i) for i, nid in enumerate(order, 1)}
    code_lang = "r" if lang == "r" or (lang == "quarto" and quarto_engine == "r") else "python"
    blocks: list[tuple[str, str, str]] = []  # (heading, summary, code)
    for nid in order:
        node = nodes[nid]
        manifest = registry.get(node.type)
        inputs: dict[str, str] = {}
        for e in wf.edges:
            if e.target == nid:
                src_manifest = registry.get(nodes[e.source].type)
                tables = [p["id"] for p in src_manifest.outputs if p["type"] == "table"]
                primary = tables[0] if tables else ""
                suffix = "" if e.source_port in (primary, "report", "chart") else f"_{e.source_port}"
                inputs[e.target_port] = variables[e.source] + suffix
        heading = node.label or manifest.data["name"]
        summary = (manifest.data.get("help") or {}).get("summary", "")
        blocks.append(
            (heading, summary, node_code(code_lang, node, manifest, variables, inputs, relative=standalone))
        )
    stamp = f"Generated by StatFlow Studio {__version__} on {date.today().isoformat()}."
    if standalone:
        blocks = _standalone_blocks(code_lang, wf, registry, blocks)
    if lang == "python":
        return _python_script(title, stamp, blocks)
    if lang == "r":
        return _r_script(title, stamp, blocks)
    return _quarto(title, stamp, blocks, code_lang)


def _ancestors(wf: Workflow, node_id: str) -> Workflow:
    """The node and every node it depends on (its upstream subgraph)."""
    keep = {node_id}
    stack = [node_id]
    while stack:
        cur = stack.pop()
        for e in wf.edges:
            if e.target == cur and e.source not in keep:
                keep.add(e.source)
                stack.append(e.source)
    return Workflow(
        nodes=[n for n in wf.nodes if n.id in keep],
        edges=[e for e in wf.edges if e.source in keep and e.target in keep],
    )


PY_SESSION = [
    "import importlib.metadata as _md",
    "import sys",
    'print("Python", sys.version.split()[0])',
    'for _pkg in ("pandas", "numpy", "scipy", "statsmodels", "scikit-learn", "matplotlib"):',
    "    try:",
    "        print(_pkg, _md.version(_pkg))",
    "    except _md.PackageNotFoundError:",
    "        pass",
]


def _standalone_blocks(
    code_lang: str, wf: Workflow, registry: NodeRegistry, blocks: list[tuple[str, str, str]]
) -> list[tuple[str, str, str]]:
    files = sorted(
        {
            resolve_file(str(n.params["path"])).name
            for n in wf.nodes
            if isinstance(n.params.get("path"), str) and n.params.get("path")
        }
    )
    seeds = sorted(
        {
            int(registry.get(n.type).resolve_params(n.params)["seed"])
            for n in wf.nodes
            if any(p["id"] == "seed" for p in registry.get(n.type).parameters)
        }
    )
    setup: list[str] = []
    if code_lang == "python":
        if files:
            setup += [
                f"# Data: put {', '.join(files)} in the same folder as this script.",
                "import os",
                "os.chdir(os.path.dirname(os.path.abspath(__file__)))",
            ]
        if seeds:
            setup.append(f"np.random.seed({seeds[0]})  # the steps also pass their seed explicitly")
        footer = "\n".join(PY_SESSION)
    else:
        if files:
            setup += [
                f"# Data: put {', '.join(files)} in the same folder as this script, and make that folder the",
                "# working directory (setwd(), or open the script from that folder in RStudio).",
            ]
        if seeds:
            setup.append(f"set.seed({seeds[0]})")
        footer = "sessionInfo()"
    head = [("Setup", "", "\n".join(setup))] if setup else []
    return [*head, *blocks, ("Session information", "", footer)]


def _python_script(title: str, stamp: str, blocks: list[tuple[str, str, str]]) -> str:
    lines = [
        f'"""{title}',
        "",
        stamp,
        "Requires: pandas, numpy, scipy, statsmodels, matplotlib",
        "(pip install pandas scipy statsmodels matplotlib).",
        '"""',
        "",
        *PY_IMPORTS,
        "",
    ]
    for heading, _summary, code in blocks:
        lines += ["", f"# %% {heading}", code]
    return "\n".join(lines).rstrip() + "\n"


def _r_script(title: str, stamp: str, blocks: list[tuple[str, str, str]]) -> str:
    lines = [
        f"# {title}",
        f"# {stamp}",
        "# Base R; some steps use the packages named in their code (readxl, haven, psych, pwr…).",
        "",
    ]
    for heading, _summary, code in blocks:
        lines += ["", f"# ---- {heading} ----", code]
    return "\n".join(lines).rstrip() + "\n"


def _quarto(title: str, stamp: str, blocks: list[tuple[str, str, str]], code_lang: str) -> str:
    header = ["---", f"title: {json.dumps(title, ensure_ascii=False)}", "format: html"]
    header += ["jupyter: python3"] if code_lang == "python" else ["engine: knitr"]
    header += ["---", "", stamp, ""]
    lines = header
    if code_lang == "python":
        lines += ["```{python}", "#| include: false", *PY_IMPORTS, "```", ""]
    for heading, summary, code in blocks:
        lines += [f"## {heading}", ""]
        if summary:
            lines += [summary, ""]
        lines += ["```{" + code_lang + "}", code, "```", ""]
    return "\n".join(lines).rstrip() + "\n"


def file_name(title: str, lang: str) -> str:
    stem = re.sub(r"[^\w\-]+", "_", title.strip(), flags=re.UNICODE).strip("_") or "analysis"
    return stem + {"python": ".py", "r": ".R", "quarto": ".qmd"}[lang]


__all__ = ["LANGUAGES", "Path", "export", "file_name", "node_code"]
