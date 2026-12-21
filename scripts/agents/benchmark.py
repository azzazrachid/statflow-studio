"""Multi-agent benchmark (plan Stage 4): rules-only, single assistant and multi-agent debate, same scenarios.

    uv run python scripts/agents/benchmark.py --provider off                 # rules debate, all 62 scenarios
    uv run python scripts/agents/benchmark.py --provider ollama --model qwen2.5:3b --modes single,multi
        --only H01 H05
    uv run python scripts/agents/benchmark.py --provider ollama --set harder --modes multi

Scenario sets: the original 50 (`tests/guide_eval/scenarios/`, Appendix D) and the harder H set
(`tests/agents_eval/scenarios/`: repeated measures, leakage, small/skewed samples, ordinal items,
multiple testing, causal wording, confounding, a rare outcome, p-hacking wording), reported separately
because the original 50 are nearly solved by the Advisor alone (ceiling effect).

Modes: ``off`` = debate with StatFlow's rules only; ``single`` = the Flow Guide assistant alone (the
guide_eval runner); ``multi`` = debate with a model per role under the fast preset (the preset auto
setup recommends on CPU-only PCs; a balanced-preset debate on this hardware exceeded 20 minutes for one
scenario in calibration). Rows are merged
into `docs/benchmarks/agents_<date>_<provider>.csv` (re-running a scenario replaces its row), and the
Markdown report is regenerated from the CSV after every scenario, so long model runs are crash-safe and
can be appended in chunks with `--only`. Every number in the report comes from these runs.

Verdict rule (plan Stage 4): multi-agent mode stays only if it beats single-agent mode on method
accuracy or on warnings (paired scenarios) at acceptable cost; the report states both comparisons and
the measured times, and draws the conclusion the numbers support.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import importlib.util
import statistics
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from statflow_core.graph import Executor, OutputCache  # noqa: E402
from statflow_core.guide import GuideSession  # noqa: E402
from statflow_core.guide import settings as guide_settings  # noqa: E402
from statflow_core.guide.agents import config as agent_config  # noqa: E402
from statflow_core.guide.agents import run_debate  # noqa: E402
from statflow_core.guide.providers import ProviderError, make_provider  # noqa: E402
from statflow_core.nodes.registry import get_registry  # noqa: E402

_spec = importlib.util.spec_from_file_location("guide_eval_run", ROOT / "scripts" / "guide_eval" / "run.py")
if _spec is None or _spec.loader is None:  # pragma: no cover - file exists in this repo
    raise RuntimeError("guide_eval runner not found")
guide_eval = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guide_eval)

OUT = ROOT / "docs" / "benchmarks"
SETS = {
    "original": ROOT / "tests" / "guide_eval" / "scenarios",
    "harder": ROOT / "tests" / "agents_eval" / "scenarios",
}
FIELDS = [
    "mode",
    "set",
    "id",
    "category",
    "language",
    "plan_ok",
    "method_ok",
    "warn_ok",
    "method",
    "seconds",
    "model_calls",
    "rounds",
    "stop_reason",
    "details",
]
MODEL_FIELDS = {"ollama": "ollama_model", "openai": "openai_model", "anthropic": "anthropic_model"}


def load_scenarios(which: str) -> list[dict[str, Any]]:
    out = []
    for name, folder in SETS.items():
        if which in ("all", name):
            for p in sorted(folder.glob("*.yaml")):
                s = yaml.safe_load(p.read_text(encoding="utf-8"))
                out.append({**s, "_set": name})
    return out


def _b(value: bool | None) -> str:
    return "" if value is None else ("true" if value else "false")


def _codes(card: dict[str, Any]) -> set[str]:
    codes = {w.get("code") for w in card.get("warnings", []) if w.get("code")}
    codes |= {u.get("code") for u in card.get("unresolved", []) if u.get("code")}
    return {c for c in codes if c}


def debate_row(s: dict[str, Any], debate: dict[str, Any], mode: str) -> dict[str, str]:
    """Score one debate-mode run (off or multi) against a scenario's expectations."""
    card = debate["card"]
    method = (card.get("method") or {}).get("node") or ""
    accepted = list(s["expected_methods"]) + list(s.get("accepted_alternatives") or [])
    method_ok = (not method) if not s["expected_methods"] else method in accepted
    plan_ok, plan_wrong = guide_eval.plan_correct(s["expected_plan"], debate.get("plan"))
    missing_warn = sorted(set(s.get("must_warn") or []) - _codes(card))
    warn_ok: bool | None = (not missing_warn) if s.get("must_warn") else None
    details = "; ".join(
        [
            *plan_wrong,
            f"method {method or 'none'} not in {accepted or '[] (none available)'}" if not method_ok else "",
            f"missing warnings: {missing_warn}" if missing_warn else "",
        ]
    )
    return {
        "mode": mode,
        "set": s["_set"],
        "id": s["id"],
        "category": s["category"],
        "language": s.get("language", "en"),
        "plan_ok": _b(plan_ok),
        "method_ok": _b(method_ok),
        "warn_ok": _b(warn_ok),
        "method": method,
        "seconds": str(round(float(debate.get("seconds", 0.0)), 1)),
        "model_calls": str(debate.get("model_calls", 0)),
        "rounds": str(debate.get("rounds", "")),
        "stop_reason": str(debate.get("stop_reason", "")),
        "details": details.strip("; "),
    }


def crash_row(s: dict[str, Any], mode: str, exc: Exception) -> dict[str, str]:
    return {
        "mode": mode,
        "set": s["_set"],
        "id": s["id"],
        "category": s["category"],
        "language": s.get("language", "en"),
        "plan_ok": "false",
        "method_ok": "false",
        "warn_ok": "false" if s.get("must_warn") else "",
        "method": "",
        "seconds": "0",
        "model_calls": "0" if mode != "single" else "",
        "rounds": "",
        "stop_reason": "",
        "details": f"crash: {type(exc).__name__}: {exc}",
    }


def merge_rows(old: list[dict[str, str]], new: list[dict[str, str]]) -> list[dict[str, str]]:
    """New rows replace held rows for the same (mode, set, id); order is stable."""
    by_key = {(r["mode"], r["set"], r["id"]): r for r in old}
    for r in new:
        by_key[(r["mode"], r["set"], r["id"])] = r
    return [by_key[k] for k in sorted(by_key, key=lambda k: (k[1], k[0], k[2]))]


def pct(rows: list[dict[str, str]], key: str) -> str:
    vals = [r[key] for r in rows if r[key] in ("true", "false")]
    if not vals:
        return "—"
    ok = sum(v == "true" for v in vals)
    return f"{100 * ok / len(vals):.0f}% ({ok}/{len(vals)})"


def _rate(rows: list[dict[str, str]], key: str) -> float | None:
    vals = [r[key] for r in rows if r[key] in ("true", "false")]
    return sum(v == "true" for v in vals) / len(vals) if vals else None


def _mean_seconds(rows: list[dict[str, str]]) -> str:
    secs = [float(r["seconds"]) for r in rows if r["seconds"]]
    return f"{statistics.mean(secs):.1f} s" if secs else "—"


def paired_verdict(rows: list[dict[str, str]]) -> list[str]:
    """Single vs multi on the scenarios both ran (the plan's keep/drop rule), as report lines."""
    single = {(r["set"], r["id"]): r for r in rows if r["mode"] == "single"}
    multi = {(r["set"], r["id"]): r for r in rows if r["mode"] == "multi"}
    both = sorted(set(single) & set(multi))
    if not both:
        return ["Single and multi have not run on any scenario together yet, so no verdict is drawn."]
    s_rows = [single[k] for k in both]
    m_rows = [multi[k] for k in both]
    warn_ids = [k for k in both if single[k]["warn_ok"] or multi[k]["warn_ok"]]
    s_warn = _rate([single[k] for k in warn_ids], "warn_ok")
    m_warn = _rate([multi[k] for k in warn_ids], "warn_ok")
    better_method = (_rate(m_rows, "method_ok") or 0) > (_rate(s_rows, "method_ok") or 0)
    better_warn = m_warn is not None and s_warn is not None and m_warn > s_warn
    n_original = sum(1 for k in both if k[0] == "original")
    lines = [
        f"Paired scenarios (both modes ran): {len(both)} "
        f"({n_original} original, {len(both) - n_original} harder).",
        f"- Method: single {pct(s_rows, 'method_ok')} vs multi {pct(m_rows, 'method_ok')}.",
        f"- Warnings (on {len(warn_ids)} paired scenarios that require one): "
        f"single {pct([single[k] for k in warn_ids], 'warn_ok')} vs "
        f"multi {pct([multi[k] for k in warn_ids], 'warn_ok')}.",
        f"- Mean time per scenario: single {_mean_seconds(s_rows)}, multi {_mean_seconds(m_rows)} "
        f"({sum(int(r['model_calls']) for r in m_rows if r['model_calls'])} model calls in multi).",
    ]
    if better_method or better_warn:
        won = "method accuracy" if better_method else "warnings"
        lines.append(
            f"**Verdict:** multi-agent mode beats single-agent mode on {won} on these paired scenarios "
            "at the measured cost above, so it stays (opt-in, Preview)."
        )
    else:
        lines.append(
            "**Verdict:** multi-agent mode does not beat single-agent mode on method accuracy or warnings "
            "on these paired scenarios, so by the Stage 4 rule it does not justify itself over the single "
            "assistant (it stays available only as a Preview experiment, off by default)."
        )
    return lines


def write_report(rows: list[dict[str, str]], provider: str, model: str, preset: str = "fast") -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = dt.date.today().isoformat()
    base = OUT / f"agents_{stamp}_{provider}"
    with base.with_suffix(".csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    lines = [
        f"# Multi-agent benchmark — {provider} ({stamp})",
        "",
        f"Generated by `scripts/agents/benchmark.py --provider {provider}` (model `{model}`). "
        f"Modes: off = rules-only debate, single = Flow Guide assistant alone, multi = debate with a model "
        f"per role ({preset} preset; the preset auto setup recommends on CPU-only PCs). Sets: "
        "original = the 50 Appendix D scenarios, harder = the H set "
        "in `tests/agents_eval/scenarios/` (reported separately; the original 50 are near the Advisor's "
        "ceiling). Re-running a scenario replaces its row; this report is regenerated from the CSV "
        "after every scenario.",
        "",
        "## Summary",
        "",
        "| Set | Mode | n | Plan | Method | Warnings | Mean time | Model calls |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for setting in ("original", "harder"):
        for mode in ("off", "single", "multi"):
            sub = [r for r in rows if r["set"] == setting and r["mode"] == mode]
            if not sub:
                continue
            warn = pct([r for r in sub if r["warn_ok"]], "warn_ok")
            calls = sum(int(r["model_calls"]) for r in sub if r["model_calls"].isdigit())
            lines.append(
                f"| {setting} | {mode} | {len(sub)} | {pct(sub, 'plan_ok')} | {pct(sub, 'method_ok')} | "
                f"{warn} | {_mean_seconds(sub)} | {calls if mode != 'single' else 'not tracked'} |"
            )
    lines += ["", "## Single vs multi (paired scenarios)", "", *paired_verdict(rows)]
    lines += [
        "",
        "## Misses",
        "",
        "| Set | Mode | Id | Method chosen | What went wrong |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        ok = r["plan_ok"] == "true" and r["method_ok"] == "true" and r["warn_ok"] != "false"
        if not ok:
            method = f"`{r['method']}`" if r["method"] else "—"
            lines.append(
                f"| {r['set']} | {r['mode']} | {r['id']} | {method} | {r['details'] or 'method miss'} |"
            )
    lines += [
        "",
        "Notes: the single assistant does not report its model-call count (the guide turn tracks latency "
        "only). A scenario with no available method (expected list empty) is correct only when no method "
        "is recommended and the design dependence is flagged. The harder set's expected methods are the "
        "statistically appropriate choice for the data as generated, whether or not StatFlow reaches it.",
        "",
        f"Raw data: `{base.with_suffix('.csv').name}`.",
        "",
    ]
    base.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    return base.with_suffix(".md")


def _provider(kind: str, model: str) -> Any:
    cfg = {**guide_settings.DEFAULTS, "provider": kind, "ai_mode": "single"}
    if model and kind in MODEL_FIELDS:
        cfg[MODEL_FIELDS[kind]] = model
    return make_provider(cfg)


def _debate_providers(kind: str, model: str, preset: str) -> dict[str, Any] | None:
    cfg = {**guide_settings.DEFAULTS, "provider": kind, "ai_mode": "multi", "agents_preset": preset}
    if model and kind in MODEL_FIELDS:
        cfg[MODEL_FIELDS[kind]] = model
    return agent_config.build_providers(cfg) or None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--provider", choices=["off", "ollama", "anthropic", "openai"], default="off")
    ap.add_argument("--model", default="")
    ap.add_argument("--modes", default="off,single,multi", help="comma list; single/multi need a provider")
    ap.add_argument("--set", choices=["original", "harder", "all"], default="all")
    ap.add_argument("--only", nargs="*", help="scenario ids (chunk long model runs)")
    ap.add_argument("--preset", default="fast", choices=sorted(agent_config.PRESETS))
    args = ap.parse_args(argv)
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    if args.provider == "off":
        modes = [m for m in modes if m == "off"]
    if not modes:
        print("No runnable modes for this provider.", file=sys.stderr)
        return 2
    try:
        single_provider = _provider(args.provider, args.model) if "single" in modes else None
        multi_providers = (
            _debate_providers(args.provider, args.model, args.preset) if "multi" in modes else None
        )
    except ProviderError as exc:
        print(f"Cannot use {args.provider}: {exc}", file=sys.stderr)
        return 2
    model_name = args.model or ("rules" if args.provider == "off" else args.provider)
    if single_provider is not None:
        model_name = getattr(single_provider, "model", model_name)
    registry = get_registry()
    executor = Executor(registry, OutputCache())
    stamp = dt.date.today().isoformat()
    csv_path = OUT / f"agents_{stamp}_{args.provider}.csv"
    rows: list[dict[str, str]] = []
    if csv_path.exists():
        rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
    rounds = agent_config.PRESETS[args.preset].rounds
    for s in load_scenarios(args.set):
        if args.only and s["id"] not in args.only:
            continue
        for mode in modes:
            try:
                if mode == "single":
                    assert single_provider is not None
                    got = guide_eval.evaluate(s, single_provider, registry, executor)
                    row = {
                        "mode": "single",
                        "set": s["_set"],
                        "id": s["id"],
                        "category": s["category"],
                        "language": s.get("language", "en"),
                        "plan_ok": _b(got["plan_ok"]),
                        "method_ok": _b(got["method_ok"]),
                        "warn_ok": _b(got["warn_ok"]),
                        "method": got["method"],
                        "seconds": str(round(got["latency_ms"] / 1000, 1)),
                        "model_calls": "",
                        "rounds": "",
                        "stop_reason": "",
                        "details": got["details"]
                        or (
                            ""
                            if got["method_ok"]
                            else f"method {got['method'] or 'none'} not in accepted list"
                        ),
                    }
                else:
                    providers = multi_providers if mode == "multi" else None
                    session = GuideSession(
                        registry,
                        executor,
                        guide_eval.workflow_for(s),
                        "read",
                        language=s.get("language", "en"),
                    )
                    debate = run_debate(
                        session,
                        s["question"],
                        providers,
                        language=s.get("language", "en"),
                        max_rounds=rounds if mode == "multi" else 3,
                    ).to_dict(s.get("language", "en"))
                    row = debate_row(s, debate, mode)
            except Exception as exc:  # a crash is a measured miss, not a lost run
                row = crash_row(s, mode, exc)
            rows = merge_rows(rows, [row])
            ok = row["plan_ok"] == "true" and row["method_ok"] == "true" and row["warn_ok"] != "false"
            print(
                f"{'ok  ' if ok else 'MISS'} {mode:<6} {row['set']:<8} {row['id']} "
                f"{row['method']:<28} {row['details'][:80]}",
                flush=True,
            )
            write_report(rows, args.provider, model_name, args.preset)
    path = write_report(rows, args.provider, model_name, args.preset)
    print(f"\nReport: {path.relative_to(ROOT)} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
