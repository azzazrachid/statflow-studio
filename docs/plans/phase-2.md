# Phase 2 — Guidance, surveys and reports (v0.3.0)

**Target:** end of March 2027 · **Started:** 2026-12-18

## Goal
A non-expert goes from a raw questionnaire file to a Word report by following StatFlow's guidance:
ask a question in their own words → an editable plan card → the Method Advisor picks a method that fits
the data (traffic lights, alternatives) → the Pitfall guardian warns about misuse → a report with a methods
section and APA citations, plus the same analysis as R, Python or Quarto code.
Everything works **with AI off**; an optional AI (local Ollama or the user's own cloud key) only acts
through the same tools and can never show a number that no node computed.

**Gate:** a non-expert completes "Analyse my questionnaire" from raw file to Word report in < 15 minutes
using only the Guide (script in `docs/usability/`); the ≤ 6-click comparison test passes (Playwright e2e).

## Scope
| Area | Deliverables |
|---|---|
| Knowledge base | `knowledge/methods.yaml`, `assumptions.yaml`, `pitfalls.yaml`, `glossary.{en,fr,ar}.yaml` (validated by schema tests) |
| Method Advisor | `core/statflow_core/advisor/`: deterministic rules engine (plan + data profile → recommended method, alternatives, pros/cons, traffic-light assumption checks computed on the data) |
| Planner (AI off) | question in en/fr/ar → plan card (outcome, grouping, predictors, design, observational/experimental, paired) by matching column names, labels and question templates |
| Pitfall guardian | workflow-level checks: many tests without correction (Holm fix node), small n, multicollinearity, causal language on observational data |
| Flow Guide | tools (`profile_data`, `propose_plan`, `recommend_methods`, `add_node`, `connect_nodes`, `set_parameters`, `run_workflow`, `explain_result`, `draft_story`) with typed schemas; plan approval before anything runs; providers: off (deterministic) / Ollama / OpenAI-compatible key stored in Windows Credential Manager; metadata-only by default; **number-grounding validator** with fallback to templates and an interception log |
| Survey toolbox | Likert handling, reverse coding, scale scores, reliability (Cronbach's α, McDonald's ω), EFA (KMO, Bartlett, minres/PA, varimax/oblimin/promax), LimeSurvey and Kobo CSV import — each validated against R (`psych`, `GPArotation`) |
| Multiple testing | `stats.adjust_p` (Holm, Bonferroni, BH) — the guardian's fix |
| Reports | Word (python-docx), HTML (self-contained) and PDF; title, methods section generated from the workflow, results with APA tables and charts, APA references; report export from the UI |
| Code export | workflow → R script, Python script, Quarto document; generated scripts are executed in tests |
| UI | Guided Journey bar (Ask → Connect → Prepare → Explore → Analyse → Interpret → Share), home with "Continue where you left off" and templates, first-launch wizard (profile, language, AI), command palette `Ctrl+K` and `/` quick-add, time-travel history (human and AI actions, restore), "Ask" box + plan card, Guide panel, glossary tooltips, AI settings |
| Templates | `templates/*.sflow`: Analyse my questionnaire, Compare groups, Relationship between two variables |
| Telemetry | local, opt-in event log (time to first value, feature use, errors); never sent |
| Evaluation | `tests/guide_eval/` 50 scenarios (Appendix D) + runner → `docs/benchmarks/guide_eval_<date>.md`; Playwright e2e for the ≤ 6-click path and < 90 s time to first value, in CI; `docs/usability/` gate script |
| Carried over | node handle hit area ≥ 24 px; Playwright e2e in CI |

## Out of scope (later)
Discoveries, Academy, Story Mode, dashboards, full fr/ar of result texts (Phase 3); Study Mode (Phase 4);
R worker plugin; Monaco editor (a read-only code view with copy/save is enough for export in v0.3).

## Decisions to record
- 0014 Knowledge base and rules engine (deterministic advisor has the final word)
- 0015 Flow Guide architecture: tools, providers, number-grounding validator
- 0016 Reports and code export (python-docx, own PDF writer choice, charts rendered by the UI)
- 0017 Survey statistics implementation (own EFA/ω code, validated against psych; no GPL dependency)
