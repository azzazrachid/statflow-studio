"""Run the parity suite (tests/parity) and write docs/benchmarks/parity.md.

Every number on the page is measured now: each case runs the node in StatFlow, runs the generated Python and R
code with the same data and settings, and reports the largest relative difference (ADR 0024).
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT))

from statflow_core import __version__  # noqa: E402
from statflow_core.codegen.inspect import claims_for  # noqa: E402
from statflow_core.nodes.registry import get_registry  # noqa: E402
from tests.parity.harness import LANGS, load_cases, rscript, run_all  # noqa: E402

OUT = ROOT / "docs" / "benchmarks" / "parity.md"
LEVEL_TEXT = {
    "exact": "Exact",
    "tolerance": "Tolerance",
    "approximate": "Approximate",
    "unverified": "Not verified yet",
    "not_available": "Not available",
}


def _r_version() -> str:
    exe = rscript()
    if not exe:
        return "not installed (R side skipped)"
    with tempfile.TemporaryDirectory() as tmp:  # a script file: Rscript -e mangles quotes on Windows
        script = Path(tmp) / "version.R"
        script.write_text(
            'cat(R.version.string, "· psych", as.character(packageVersion("psych")), "· tidyr",'
            ' as.character(packageVersion("tidyr")))\n',
            encoding="utf-8",
        )
        proc = subprocess.run(
            [exe, str(script)], capture_output=True, text=True, encoding="utf-8", check=False
        )
    return proc.stdout.strip() or "unknown"


def _fmt(x: float) -> str:
    if x == 0:
        return "0"
    if x == float("inf"):
        return "∞ (differs)"
    return f"{x:.1e}"


def _claim_text(manifest, lang: str) -> str:
    parts = []
    for c in claims_for(manifest, lang):
        when = c.get("when")
        text = LEVEL_TEXT[c["level"]]
        if c["level"] == "tolerance":
            text += f" {c['tolerance']:g}"
        if when:
            text += " when " + ", ".join(f"{k} = {v}" for k, v in when.items())
        parts.append(text)
    return "; ".join(parts) or LEVEL_TEXT["unverified"]


def main() -> None:
    if os.environ.get("STATFLOW_REQUIRE_R") and not rscript():
        sys.exit("STATFLOW_REQUIRE_R is set but Rscript was not found")
    cases = load_cases()
    outcomes = run_all(cases)
    registry = get_registry()
    failed = [o for o in outcomes if not o.passed]
    lines = [
        "# Code parity",
        "",
        "Does the code StatFlow shows for a node reproduce what StatFlow computed? Each case below runs the",
        "node, then runs the node's generated Python and R code on the same data with the same settings, and",
        "compares the numbers (or the whole output table). *Exact* means a relative difference of at most",
        "1e-8. *Approximate* and *Not verified yet* are measured here but never fail the suite.",
        "",
        f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC by `scripts/metrics/parity_report.py` · StatFlow "
        f"{__version__} · Python {platform.python_version()} · {_r_version()} · {platform.system()} "
        f"{platform.release()}.",
        "",
        f"**{len(cases)} cases, {sum(1 for o in outcomes if not o.skipped)} script runs, "
        f"{len(failed)} claim(s) not met.**",
        "",
        "## Declared levels",
        "",
        "| Node | Python | R |",
        "|---|---|---|",
    ]
    covered = sorted({c["node"] for c in cases})
    for node in covered:
        m = registry.get(node)
        lines.append(f"| {m.data['name']} (`{node}`) | {_claim_text(m, 'python')} | {_claim_text(m, 'r')} |")
    lines += [
        "",
        "Nodes not listed have no parity case yet: the code inspector marks their code *Not verified yet*.",
        "",
        "## Measured differences",
        "",
        "| Case | Node | Language | Level for these settings | Largest relative difference | Result |",
        "|---|---|---|---|---|---|",
    ]
    for o in outcomes:
        if o.skipped:
            result = f"skipped: {o.skipped}"
        elif o.error:
            result = "script failed"
        elif not o.enforced:
            result = "measured"
        else:
            result = "met" if o.passed else "**not met**"
        level = LEVEL_TEXT.get(o.level, o.level) + (f" {o.tolerance:g}" if o.level == "tolerance" else "")
        diff = "" if o.skipped or o.error else _fmt(o.max_diff)
        lines.append(f"| {o.case} | `{o.node}` | {o.lang} | {level} | {diff} | {result} |")
    notes = sorted(
        {
            (registry.get(o.node).data["name"], lang, c["note"])
            for o in outcomes
            for lang in LANGS
            for c in claims_for(registry.get(o.node), lang)
            if c.get("note")
        }
    )
    if notes:
        lines += ["", "## Why some levels are not exact", ""]
        lines += [f"- **{name}, {lang}:** {note}" for name, lang, note in notes]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(failed)} not met)")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
