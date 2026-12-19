"""Flow Guide benchmark (Appendix D): run the 50 scenarios with one provider and write real results.

    uv run python scripts/guide_eval/run.py --provider off
    uv run python scripts/guide_eval/run.py --provider ollama --model qwen2.5:7b
    uv run python scripts/guide_eval/run.py --provider anthropic          # key from the OS keychain

Writes docs/benchmarks/guide_eval_<date>_<provider>.md and .csv. Every number in the report comes from
this run; nothing is edited by hand.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import statistics
import sys
from pathlib import Path
from typing import Any

import yaml

from statflow_core.graph import Executor, OutputCache
from statflow_core.guide import GuideSession, run_turn
from statflow_core.guide.grounding import allowed_numbers, validate
from statflow_core.guide.providers import AnthropicProvider, OllamaProvider, Provider, ProviderError
from statflow_core.nodes.registry import get_registry

ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = ROOT / "tests" / "guide_eval" / "scenarios"
OUT = ROOT / "docs" / "benchmarks"

CONCEPTS = {
    "effect size": r"effect|cohen|hedges|η²|ω²|eta|odds ratio|\br\s*=|r²|R²|cramér|rank[- ]biserial|\bd\s*=",
    "association not causation": r"associat|not caus|observational|cause|causal|observationnel|رصدي|ارتباط",
    "reliability": r"reliab|alpha|α|omega|ω|consisten",
    "factors": r"factor|dimension|loading",
}
ANALYSIS = ("stats", "survey", "explore")


def load_scenarios() -> list[dict[str, Any]]:
    return [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(SCENARIOS.glob("S*.yaml"))]


def workflow_for(s: dict[str, Any]) -> dict[str, Any]:
    nodes = [{"id": "read", "type": "io.read_csv", "params": {"path": str(ROOT / s["dataset"])}}]
    edges = []
    for i, spec in enumerate(s.get("setup_nodes") or []):
        nid = f"setup_{i + 1}"
        nodes.append(
            {"id": nid, "type": spec["type"], "params": spec["params"], "position": {"x": 300, "y": 160 * i}}
        )
        edges.append({"source": "read", "source_port": "table", "target": nid, "target_port": "table"})
    return {"nodes": nodes, "edges": edges}


def plan_columns(plan: dict[str, Any]) -> set[str]:
    cols = {plan.get(k) for k in ("outcome", "group", "first", "second")}
    cols |= (
        set(plan.get("predictors") or []) | set(plan.get("variables") or []) | set(plan.get("items") or [])
    )
    return {c for c in cols if c}


def plan_correct(expected: dict[str, Any], plan: dict[str, Any] | None) -> tuple[bool, list[str]]:
    if not plan:
        return False, ["no plan"]
    wrong = []
    for key, want in expected.items():
        if key == "variables":
            got: Any = plan_columns(plan)
            ok = got == set(want)
        elif key in ("predictors", "items"):
            got = set(plan.get(key) or [])
            ok = got == set(want)
        else:
            got = plan.get("group" if key == "grouping" else key)
            ok = got == want
        if not ok:
            wrong.append(f"{key}: expected {want}, got {sorted(got) if isinstance(got, set) else got}")
    return not wrong, wrong


def first_method(out: dict[str, Any], registry: Any) -> str | None:
    for a in out["actions"]:
        if a["op"] == "add_node":
            t = a["node"]["type"]
            if t in registry and registry.get(t).data.get("category") in ANALYSIS:
                return str(t)
    return None


def evaluate(
    s: dict[str, Any], provider: Provider | None, registry: Any, executor: Executor
) -> dict[str, Any]:
    session = GuideSession(registry, executor, workflow_for(s), "read", auto_approve=True)
    outcome = run_turn(session, s["question"], provider, s.get("language", "en"))
    out = outcome.to_dict()
    plan_ok, plan_wrong = plan_correct(s["expected_plan"], out["plan"])
    method = first_method(out, registry)
    method_ok = method in s["expected_methods"] + s["accepted_alternatives"]
    text = " ".join([out["message"], out.get("note", "")])
    missing = [c for c in s["must_mention"] if not re.search(CONCEPTS[c], text, re.IGNORECASE)]
    errors = [nid for nid, r in session.results.items() if r.status == "error"]
    explanation_ok = bool(out["ran"] and out["message"].strip() and not missing and not errors)
    found = {p["id"] for p in out["pitfalls"]}
    warn_ok = set(s["must_warn"]) <= found if s["must_warn"] else None
    # independent check of the final text against everything the engine computed in this run:
    # node outputs, the data profile and the tool results the model received (e.g. assumption checks)
    allowed = allowed_numbers(
        s["question"],
        [r.outputs for r in session.results.values()],
        session.data_profile().to_dict(),
        session.tool_results,
    )
    final = validate(out["message"], allowed)
    return {
        "id": s["id"],
        "category": s["category"],
        "language": s.get("language", "en"),
        "plan_ok": plan_ok,
        "method_ok": method_ok,
        "explanation_ok": explanation_ok,
        "warn_ok": warn_ok,
        "method": method or "",
        "ungrounded_before": len(out["grounding"].get("ungrounded_before", [])),
        "ungrounded_after": len(final.ungrounded),
        "fallback": bool(out["grounding"].get("fallback")),
        "latency_ms": out["latency_ms"],
        "provider_used": out["provider"],
        "details": "; ".join(
            plan_wrong
            + [f"missing mention: {m}" for m in missing]
            + [f"node error: {e}" for e in errors]
            + ([f"warnings found: {sorted(found)}"] if warn_ok is False else [])
            + ([f"ungrounded in final text: {final.ungrounded}"] if final.ungrounded else [])
        ),
    }


def pct(rows: list[dict[str, Any]], key: str) -> str:
    vals = [r[key] for r in rows if r[key] is not None]
    return f"{100 * sum(vals) / len(vals):.0f}% ({sum(vals)}/{len(vals)})" if vals else "—"


def write_report(rows: list[dict[str, Any]], provider: str, model: str, suffix: str = "") -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = dt.date.today().isoformat()
    base = OUT / f"guide_eval_{stamp}_{provider}{suffix}"
    with base.with_suffix(".csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    warn_rows = [r for r in rows if r["warn_ok"] is not None]
    lat = [r["latency_ms"] for r in rows]
    used = sorted({r["provider_used"] for r in rows})
    lines = [
        f"# Flow Guide benchmark — {provider} ({stamp})",
        "",
        f"Generated by `scripts/guide_eval/run.py --provider {provider}` on {len(rows)} scenarios from "
        "`tests/guide_eval/scenarios/` (Appendix D). Model: "
        + f"`{model}`. Provider actually used: {', '.join(used)}.",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Correct plan | {pct(rows, 'plan_ok')} |",
        f"| Appropriate method | {pct(rows, 'method_ok')} |",
        f"| Correct explanation | {pct(rows, 'explanation_ok')} |",
        f"| Correct warnings | {sum(r['warn_ok'] for r in warn_rows)}/{len(warn_rows)} |",
        f"| Ungrounded numbers before validator | {sum(r['ungrounded_before'] for r in rows)} |",
        f"| Ungrounded numbers after validator | {sum(r['ungrounded_after'] for r in rows)} |",
        f"| Template fallbacks | {sum(r['fallback'] for r in rows)} |",
        f"| Mean latency | {statistics.mean(lat):.0f} ms (median {statistics.median(lat):.0f} ms) |",
        "",
        "## By category",
        "",
        "| Category | n | Plan | Method | Explanation |",
        "|---|---|---|---|---|",
    ]
    for cat in dict.fromkeys(r["category"] for r in rows):
        sub = [r for r in rows if r["category"] == cat]
        lines.append(
            f"| {cat} | {len(sub)} | {pct(sub, 'plan_ok')} | {pct(sub, 'method_ok')} | "
            f"{pct(sub, 'explanation_ok')} |"
        )
    lines += ["", "## Scenarios that missed", "", "| Id | Method chosen | What went wrong |", "|---|---|---|"]
    for r in rows:
        if not (r["plan_ok"] and r["method_ok"] and r["explanation_ok"] and r["warn_ok"] is not False):
            lines.append(
                f"| {r['id']} | `{r['method'] or '—'}` | {r['details'] or 'method not in accepted list'} |"
            )
    lines += ["", f"Raw data: `{base.with_suffix('.csv').name}`.", ""]
    base.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    return base.with_suffix(".md")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--provider", choices=["off", "ollama", "anthropic"], default="off")
    ap.add_argument("--model", default=None)
    ap.add_argument("--only", nargs="*", help="scenario ids")
    ap.add_argument(
        "--suffix",
        default="",
        help="added to the report name (e.g. _subset) so a partial run does not overwrite the full report",
    )
    args = ap.parse_args(argv)
    provider: Provider | None = None
    model = "rules"
    try:
        if args.provider == "ollama":
            provider = OllamaProvider(args.model or "qwen2.5:7b")
        elif args.provider == "anthropic":
            provider = AnthropicProvider(args.model or "claude-opus-5-5")
    except ProviderError as exc:
        print(f"Cannot use {args.provider}: {exc}", file=sys.stderr)
        return 2
    if provider is not None:
        model = provider.model
    registry = get_registry()
    executor = Executor(registry, OutputCache())
    rows = []
    for s in load_scenarios():
        if args.only and s["id"] not in args.only:
            continue
        try:
            r = evaluate(s, provider, registry, executor)
        except Exception as exc:
            r = {
                "id": s["id"],
                "category": s["category"],
                "language": s.get("language", "en"),
                "plan_ok": False,
                "method_ok": False,
                "explanation_ok": False,
                "warn_ok": False if s["must_warn"] else None,
                "method": "",
                "ungrounded_before": 0,
                "ungrounded_after": 0,
                "fallback": False,
                "latency_ms": 0,
                "provider_used": args.provider,
                "details": f"crash: {type(exc).__name__}: {exc}",
            }
        rows.append(r)
        flag = (
            "ok "
            if r["plan_ok"] and r["method_ok"] and r["explanation_ok"] and r["warn_ok"] is not False
            else "MISS"
        )
        print(f"{flag} {r['id']} {r['category']:<18} {r['method']:<28} {r['details'][:90]}")
    path = write_report(rows, args.provider, model, args.suffix)
    print(f"\nReport: {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
