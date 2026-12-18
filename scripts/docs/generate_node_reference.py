"""Generate docs/reference/nodes/ from the node manifests (one page per node + index)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "core"))

from statflow_core.nodes.registry import NodeRegistry  # noqa: E402

OUT = ROOT / "docs" / "reference" / "nodes"
CATEGORY = {
    "io": "Data",
    "prep": "Prepare",
    "explore": "Explore",
    "stats": "Analyse",
    "survey": "Survey",
    "viz": "Visualize",
    "bi": "Business intelligence",
    "report": "Report",
}


def page(m) -> str:
    d = m.data
    h = d["help"]
    lines = [
        f"# {d['name']}",
        "",
        f"`{d['id']}` · version {d['version']} · engine: {d['engine']} · "
        f"category: {CATEGORY.get(d['category'], d['category'])}",
        "",
        f"**{h['summary']}**",
        "",
    ]
    if h.get("plain"):
        lines += [h["plain"], ""]
    if h.get("when_to_use"):
        lines += [f"**When to use:** {h['when_to_use']}", ""]
    if h.get("when_not_to_use"):
        lines += [f"**When not to use:** {h['when_not_to_use']}", ""]
    if h.get("example"):
        lines += [f"**Example:** {h['example']}", ""]

    def ports(title: str, items: list) -> list[str]:
        if not items:
            return [f"## {title}", "", "None.", ""]
        out = [f"## {title}", "", "| Port | Type |", "|---|---|"]
        out += [f"| {p.get('label', p['id'])} (`{p['id']}`) | {p['type']} |" for p in items]
        return [*out, ""]

    lines += ports("Inputs", d["inputs"]) + ports("Outputs", d["outputs"])
    lines += ["## Parameters", ""]
    if d["parameters"]:
        lines += ["| Parameter | Type | Default | Level | Description |", "|---|---|---|---|---|"]
        for p in d["parameters"]:
            default = p.get("default", "")
            default = repr(default) if default not in ("", None) else "—"
            opts = f" Options: {', '.join(repr(o) for o in p['options'])}." if p.get("options") else ""
            desc = (p.get("description", "") + opts).replace("|", "\\|")
            lines.append(
                f"| {p['label']} (`{p['id']}`) | {p['type']} | `{default}` | "
                f"{p.get('level', 'beginner')} | {desc} |"
            )
    else:
        lines.append("None.")
    lines.append("")
    if d.get("citations"):
        lines += ["## References", "", *[f"- {c}" for c in d["citations"]], ""]
    lines += ["---", f"*Generated from `{m.path.relative_to(ROOT).as_posix()}`.*", ""]
    return "\n".join(lines)


def main() -> None:
    reg = NodeRegistry().discover([ROOT / "toolboxes"])
    if reg.errors:
        raise SystemExit("\n".join(reg.errors))
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.md"):
        old.unlink()
    index = [
        "# Node reference",
        "",
        "Generated from the node manifests (`toolboxes/*/nodes/*/node.yaml`).",
        "",
        "| Node | Id | Category | Summary |",
        "|---|---|---|---|",
    ]
    for m in reg.all():
        fname = m.id.replace(".", "_") + ".md"
        (OUT / fname).write_text(page(m), encoding="utf-8")
        index.append(
            f"| [{m.data['name']}]({fname}) | `{m.id}` | {CATEGORY.get(m.data['category'])} | "
            f"{m.data['help']['summary']} |"
        )
    (OUT / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"{len(reg.all())} node pages written to {OUT}")


if __name__ == "__main__":
    main()
