"""Code inspector (brief §6, ADR 0024): what a node runs, its equivalents, a standalone script, the packages
it uses and a plain explanation.

* **Executed code** is the node's own ``impl.py``, read from the very file the engine imports, plus the
  StatFlow helper modules it calls, shown verbatim with the settings it is called with. Nothing is generated,
  so it cannot diverge from what runs.
* **Equivalent code** comes from the node's ``code_template`` (Python and R), with the equivalence level the
  manifest declares; ``tests/parity`` fails when a claim is not met. Languages without a claim say "not
  verified".
* **Parameter lines**: which lines each setting controls. In the executed code, the lines that read it; in
  generated code, the lines that change when the setting changes (rendered twice and compared).
"""

from __future__ import annotations

import ast
import hashlib
import importlib.metadata as md
import re
import sys
from functools import cache
from pathlib import Path
from typing import Any

from statflow_core.codegen import export, node_code, py_literal
from statflow_core.graph.model import Workflow
from statflow_core.nodes.manifest import NodeManifest
from statflow_core.nodes.registry import NodeRegistry
from statflow_core.nodes.validation import is_visible, matches
from statflow_core.paths import core_source_root, resource_root

LEVELS = ("exact", "tolerance", "approximate", "not_available")
DEFAULT_TOLERANCE = {"exact": 1e-8}

# well-known references for the packages nodes use (feed the methods section later)
CITATIONS = {
    "numpy": "Harris, C. R., et al. (2020). Array programming with NumPy. Nature, 585, 357–362.",
    "scipy": "Virtanen, P., et al. (2020). SciPy 1.0: Fundamental algorithms for scientific computing in "
    "Python. Nature Methods, 17, 261–272.",
    "pandas": "McKinney, W. (2010). Data structures for statistical computing in Python. Proceedings of the "
    "9th Python in Science Conference, 56–61.",
    "statsmodels": "Seabold, S., & Perktold, J. (2010). statsmodels: Econometric and statistical modeling "
    "with Python. Proceedings of the 9th Python in Science Conference.",
    "scikit-learn": "Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. Journal of "
    "Machine Learning Research, 12, 2825–2830.",
    "R": "R Core Team. R: A language and environment for statistical computing. R Foundation for "
    "Statistical Computing, Vienna, Austria.",
}
R_BASE = {"stats", "graphics", "grDevices", "utils", "base", "methods"}


# ----------------------------------------------------------------------------- executed code
def _module_file(module: str) -> Path | None:
    if not module.startswith("statflow_core"):
        return None
    base = core_source_root() / Path(*module.split("."))
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _imports(source: str) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.append(node.module)
    return list(dict.fromkeys(found))


def _display_path(path: Path, manifest: NodeManifest) -> str:
    for root, prefix in ((core_source_root(), "core/"), (resource_root(), "")):
        try:
            return prefix + path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
    return path.name


def executed_code(manifest: NodeManifest, params: dict[str, Any]) -> dict[str, Any]:
    impl = manifest.directory / manifest.data["entrypoint"]
    source = impl.read_text(encoding="utf-8")
    files = [
        {
            "path": _display_path(impl, manifest),
            "role": "node",
            "code": source,
            "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        }
    ]
    for module in _imports(source):
        path = _module_file(module)
        if path is None or module in ("statflow_core.nodes.types",):
            continue
        text = path.read_text(encoding="utf-8")
        files.append(
            {
                "path": _display_path(path, manifest),
                "role": "helper",
                "module": module,
                "code": text,
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            }
        )
    call = (
        f"# StatFlow calls run(inputs, params, ctx) in {files[0]['path']} (node {manifest.id} "
        f"{manifest.version}) with:\nparams = {_pretty_py(params)}"
    )
    return {"language": "python", "call": call, "files": files}


def _pretty_py(params: dict[str, Any]) -> str:
    if not params:
        return "{}"
    inner = ",\n".join(f"    {py_literal(k)}: {py_literal(v)}" for k, v in params.items())
    return "{\n" + inner + ",\n}"


def executed_param_lines(source: str, params: list[str]) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    lines = source.splitlines()
    for pid in params:
        pat = re.compile(rf"""params(?:\[|\.get\()\s*["']{re.escape(pid)}["']""")
        hits = [i + 1 for i, line in enumerate(lines) if pat.search(line)]
        if hits:
            out[pid] = hits
    return out


# ----------------------------------------------------------------------------- equivalent code
def claims_for(manifest: NodeManifest, lang: str) -> list[dict[str, Any]]:
    """The declared claims of one language, as a list (a single claim applies to every setting)."""
    raw = (manifest.data.get("equivalence") or {}).get(lang)
    if not raw:
        return []
    return [dict(c) for c in (raw if isinstance(raw, list) else [raw])]


def claim(manifest: NodeManifest, lang: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """The equivalence level of ``lang`` code for these settings (first matching ``when``)."""
    if not (manifest.data.get("code_template") or {}).get(lang):
        return {"level": "not_available"}
    resolved = manifest.resolve_params(params or {}) if params is not None else {}
    for c in claims_for(manifest, lang):
        when = c.pop("when", None) or {}
        if all(matches(resolved.get(k), v) for k, v in when.items()):
            if c["level"] in DEFAULT_TOLERANCE and "tolerance" not in c:
                c["tolerance"] = DEFAULT_TOLERANCE[c["level"]]
            return c
    return {"level": "unverified"}


def snippet(lang: str, node: Any, manifest: NodeManifest) -> str:
    """The node's code on its own: input table ``data``, result ``result``."""
    inputs = {p["id"]: ("data" if i == 0 else f"data_{p['id']}") for i, p in enumerate(manifest.inputs)}
    return node_code(lang, node, manifest, {node.id: "result"}, inputs)


def _perturb(spec: dict[str, Any], value: Any) -> Any:
    t = spec["type"]
    if t == "boolean":
        return not bool(value)
    if t in ("integer", "number"):
        return (value or 0) + (1 if t == "integer" else 0.0123)
    if t == "enum":
        others = [o for o in spec.get("options", []) if o != value]
        return others[0] if others else value
    if t == "columns":
        return [*list(value or []), "__statflow_probe__"]
    return "__statflow_probe__"


def generated_param_lines(render: Any, node: Any, manifest: NodeManifest) -> dict[str, list[int]]:
    """Lines that differ when one setting changes (0-based diff of two renders)."""
    base = render(node).splitlines()
    resolved = manifest.resolve_params(node.params)
    out: dict[str, list[int]] = {}
    for spec in manifest.parameters:
        if spec["type"] == "file" or not is_visible(spec, resolved):
            continue
        probe = node.model_copy(
            update={"params": {**node.params, spec["id"]: _perturb(spec, resolved.get(spec["id"]))}}
        )
        try:
            other = render(probe).splitlines()
        except Exception:
            continue
        if len(other) != len(base):
            # lines added or removed: highlight the lines of the base whose text is gone
            gone = [i + 1 for i, line in enumerate(base) if line not in other]
            if gone:
                out[spec["id"]] = gone
            continue
        changed = [i + 1 for i, (a, b) in enumerate(zip(base, other, strict=True)) if a != b]
        if changed:
            out[spec["id"]] = changed
    return out


# ----------------------------------------------------------------------------- dependencies
@cache
def _packages() -> dict[str, list[str]]:
    return dict(md.packages_distributions())


def _distribution(top: str) -> str | None:
    dists = _packages().get(top) or []
    return dists[0] if dists else None


def _licence(dist: str) -> str:
    meta = md.metadata(dist)
    expr = meta.get("License-Expression")
    if expr:
        return str(expr)
    classifiers = [
        c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")
    ]
    if classifiers:
        return ", ".join(classifiers)
    lic = (meta.get("License") or "").strip()
    return lic.splitlines()[0][:80] if lic else "see package"


def python_dependencies(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tops: list[str] = []
    for f in files:
        for module in _imports(f["code"]):
            top = module.split(".")[0]
            if top not in tops:
                tops.append(top)
    out = []
    for top in tops:
        if top in ("statflow_core", "__future__") or top in sys.stdlib_module_names:
            continue
        dist = _distribution(top)
        if dist is None:
            continue
        name = md.metadata(dist)["Name"]
        out.append(
            {
                "language": "python",
                "package": name,
                "import": top,
                "version": md.version(dist),
                "licence": _licence(dist),
                "citation": CITATIONS.get(name.lower(), ""),
            }
        )
    return out


def r_dependencies(code: str) -> list[dict[str, Any]]:
    pkgs = set(re.findall(r"library\(([\w.]+)\)", code)) | set(re.findall(r"\b([A-Za-z][\w.]*)::", code))
    out = [
        {
            "language": "r",
            "package": "R (stats, graphics)",
            "version": "",
            "licence": "GPL-2 | GPL-3",
            "citation": CITATIONS["R"],
        }
    ]
    for p in sorted(pkgs - R_BASE):
        out.append({"language": "r", "package": p, "version": "", "licence": "see CRAN", "citation": ""})
    return out


# ----------------------------------------------------------------------------- explanation
def _value_text(spec: dict[str, Any], value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(map(str, value)) if value else "—"
    if spec["type"] == "enum":
        return str((spec.get("option_labels") or {}).get(str(value), value))
    if isinstance(value, bool):
        return "✓" if value else "✗"
    return "—" if value in (None, "") else str(value)


def explanation(
    manifest: NodeManifest, params: dict[str, Any], claims: dict[str, Any], language: str = "en"
) -> dict[str, Any]:
    """Deterministic: the node's help text and every setting in effect (defaults marked), translated."""
    from statflow_core.nodes.i18n import localized_manifest

    data = localized_manifest(manifest, language)
    help_ = data.get("help") or {}
    settings = []
    for spec in data.get("parameters", []):
        if spec["type"] == "file" or not is_visible(spec, params):
            continue
        value = params.get(spec["id"])
        settings.append(
            {
                "id": spec["id"],
                "label": spec.get("label", spec["id"]),
                "value": _value_text(spec, value),
                "default": value == spec.get("default"),
                "description": spec.get("description", ""),
            }
        )
    return {
        "summary": help_.get("summary", ""),
        "plain": help_.get("plain", ""),
        "settings": settings,
        "equivalence": claims,
        "citations": list(manifest.data.get("citations", [])),
    }


# ----------------------------------------------------------------------------- everything
def _block_start(script: str, heading: str, lang: str) -> int:
    """0-based line index where a node's code starts in an exported script (after its heading line)."""
    marker = f"# %% {heading}" if lang == "python" else f"# ---- {heading} ----"
    lines = script.splitlines()
    idx = max((i for i, line in enumerate(lines) if line == marker), default=-1)
    return idx + 1


def code_view(
    workflow: Workflow, node_id: str, registry: NodeRegistry, language: str = "en"
) -> dict[str, Any]:
    from statflow_core.project.migrations import migrate_workflow

    wf, _ = migrate_workflow(workflow, registry)
    node = wf.node(node_id)
    manifest = registry.get(node.type)
    params = manifest.resolve_params(node.params)
    executed = executed_code(manifest, params)
    ids = [p["id"] for p in manifest.parameters]
    executed["param_lines"] = executed_param_lines(executed["files"][0]["code"], ids)
    claims = {lang: claim(manifest, lang, node.params) for lang in ("python", "r")}
    equivalent = []
    standalone = {}
    heading = node.label or manifest.data["name"]
    for lang in ("python", "r"):
        lines = generated_param_lines(lambda n, lang=lang: snippet(lang, n, manifest), node, manifest)
        equivalent.append(
            {
                "language": lang,
                "code": snippet(lang, node, manifest),
                "claim": claims[lang],
                "param_lines": lines,
            }
        )
        script = export(wf, lang, title=heading, registry=registry, upto=node_id, standalone=True)
        # the node's block has the same lines as its snippet (only variable names differ)
        start = _block_start(script, heading, lang)
        standalone[lang] = {
            "code": script,
            "param_lines": {k: [start + i for i in v] for k, v in lines.items()},
        }
    deps = python_dependencies(executed["files"])
    r_code = str(next(e["code"] for e in equivalent if e["language"] == "r"))
    return {
        "node_id": node_id,
        "type": manifest.id,
        "version": manifest.version,
        "executed": executed,
        "equivalent": equivalent,
        "standalone": standalone,
        "dependencies": {"python": deps, "r": r_dependencies(r_code)},
        "explanation": explanation(manifest, params, claims, language),
    }
