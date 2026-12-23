# CLAUDE.md — StatFlow Studio

The master specification is `STATFLOW_MASTER_PROMPT_v2.md` (phases, rules, appendices). This file is the
working summary: architecture, commands, conventions, decisions. Keep it current.

## Current state
Next phase (brief `STATFLOW_NEXT_PHASE_PROMPT_v2.md`, plan `docs/plans/next-phase.md`): Stage 1 done (v0.5.0-1:
schema v2, validation engine, migrations, column propagation), Stage 2 done (v0.5.0-2: redesigned nodes, run
policy, look-only re-render, provenance, logistic Predict mode), Stage 3 done (v0.5.0-3: code inspector,
tested equivalence, parity suite, custom nodes), Stage 4 done (v0.5.0-4: bottom dock, model selector,
OpenAI-compatible provider, sharing levels, PII and prompt-injection guards, streaming), Stage 5 done (v0.5.0-5:
@/#// references, change sets with diff cards and impact levels, deterministic command parser,
`tests/ai_actions/` 72 cases), Stage 6 done (v0.5.0-6: appropriateness checks via check nodes, workflow
path, troubleshooting, unsound-request warnings, batch theme, `add_node` change sets, Report tab with outline,
automatic methods + reproducibility appendix, AI drafts marked; 83 AI action cases). Stage 7 done (the last
item: PCA, k-means, decision tree and survival in the Advisor's knowledge base).
Multi-agent phase (brief: the user's "Multi-Agent Method Advisor & AI Code Workspace" prompt, plan
`docs/plans/multi-agent.md`, ADR 0028/0029; versions `0.6.0-N` / core `0.6.0aN`): Stage 1 done (v0.6.0-1:
agents framework, evidence ledger, Advisor-gated Moderator, `/api/agents/recommend`), Stage 2 done (v0.6.0-2:
up to 3 rounds, `/debate` + recommendation card, `ui.debates` in the report appendix), code workspace done
ahead of order at the user's request (v0.6.0-3: Code tab, Python/R consoles, save as node, optional OpenCode
agent over ACP; ADR 0029 accepted). Stage 3 (configuration: modes, auto setup, presets, model per
agent, time/cost estimate) done (v0.6.0-4: 708 Python + 90 web tests green, e2e `agents-config` green).
Stage 4 (benchmark) is done: paired single-vs-multi runs (`scripts/agents/benchmark.py`, reports in
`docs/benchmarks/agents_2026-12-21_*.md`) — multi beats single on method and warnings with qwen2.5:3b, but
matches rules-only on all 18 paired scenarios, so it stays opt-in Preview. Phase 4 (v1.0.0) done:
Stages 1-3 (Study Mode engine, interface and analysis: anonymous sessions per participant and condition,
tasks T1-T5, SUS/NASA-TLX/transparency/quiz scores, CSV export, en/fr/ar texts, `/api/study`, consent and
task panel, generated paired-analysis project + R script; plan `docs/plans/phase-4.md`, protocol
`docs/study/protocol.md`), Stage 4 (local opt-in usage log and its Settings section), Stage 5 (thesis
figures fig17-fig29 via `docs-shots/thesis.spec.ts` and the Study Mode how-to), Stage 6 (CITATION at 1.0.0,
Zenodo steps, JOSS draft in `paper/`, StatFlow-Bench under CC BY 4.0 in `bench/statflow-bench/`), Stage 7
(version 1.0.0 everywhere, benchmarks regenerated from real runs; the `v1.0.0` tag and release are the
user's action).
Phase 3 (v0.4.0) - Discoveries, Academy, Story/Dashboard, fr/ar node texts, accessibility, copy
chart/table, report themes, classic menus, performance pass, signed updater. Phase 2 (v0.3.0) Flow Guide,
Advisor, surveys, reports, code export; Phase 1 (v0.2.0) data + classical statistics; Phase 0 (v0.1.0)
skeleton. See `PROGRESS.md`, `docs/plans/phase-{0,1,2,3}.md`.
Next: the post-thesis ideas in `ROADMAP.md` (Phase 5+).

## Architecture
```
apps/web        React 18 + TS + Vite + React Flow (@xyflow/react 13) + Zustand + Tailwind 4 + i18next
apps/desktop    Tauri 2 shell (Rust). Starts the frozen Python core as a child process (src-tauri/src/sidecar.rs)
core/statflow_core   Python 3.12 package: FastAPI API, node contract, DAG executor, .sflow projects
  data/          meta (labels/measures in df.attrs["statflow"]), io helpers, labels, expressions (ADR 0011)
  stats/         report (Report/Table/Check, ADR 0010), apa, columns, assumptions, effects, nonparametric,
                 posthoc, models (OLS/logit), contingency, palette (Okabe–Ito)
  advisor/       profile, plan (question → Plan, en/fr/ar), engine (recommend/verify, ADR 0014), pitfalls
  guide/         tools (GuideSession), agent (deterministic + model loop, history, grounded streaming, cancel),
                 build (/build: goal -> analysis + check node as one change set),
                 grounding, providers (Ollama, OpenAI-compatible, Claude: chat/stream/health/capabilities;
                 opencode.py: OpenCode over ACP is the interface's hosted/local provider),
                 modes (tools / JSON / parser), privacy (sharing levels, PII masking, <data> wrapping),
                 budget (token budget), hardware (RAM/VRAM, Ollama sizes and pull), settings (ADR 0015, 0026),
                 references (@/#// and natural phrases → node ids or a question), commands (deterministic
                 parser), changeset (validator, ADR 0025), interact (clarify / slash commands / parser fast path),
                assist (appropriateness via check nodes, path, troubleshoot, unsound warnings; ADR 0027),
                draft (AI report paragraphs: results only, grounded, always drafts),
                agents/ (multi-agent: schema, ledger, roles with rules parts, model agents, moderator, run;
                ADR 0028 — agents cite ledger refs only, the Advisor gates the decision)
  workspace/     code workspace (ADR 0029): kernel (Python console process, `--kernel`), session (idle stop),
                 rrun (user's Rscript, .RData), agent (OpenCode over ACP: isolated XDG, ask rules, consent)
  reports/       document model (+ optional outline from project `ui.report`), render (docx/html/pdf, Noto
                 fonts, Arabic RTL, APA Table/Figure labels), interpret (ADR 0016), reproducibility (methods
                 from the run, SHA-256, settings table, workflow diagram via matplotlib, session; ADR 0027),
                 certificate (re-run proof: step hashes, data fingerprints, identical or not)
  codegen/       workflow → Python/R/Quarto (templates in scripts/codegen/templates_source.py)
  nodes/i18n.py  node translations: <node dir>/i18n/{fr,ar}.yaml merged into manifests; results re-rendered
                 from NodeResult.template_values in the requested language (ADR 0021)
  academy/       missions (knowledge/academy/missions.yaml) checked on the real workflow (ADR 0019)
  study/         Study Mode (Phase 4): anonymous sessions, tasks T1-T5, SUS/NASA-TLX scores, CSV export,
                 en/fr/ar instrument texts (i18n/)
  telemetry/     local-only usage log (HEART metrics, opt-in, never sent): settings, events, summary, export
  research/      StatFlow Research: one project per folder (context, variables, references, stages, notes)
  story/         Story Mode + dashboard (KPIs, misleading-chart warnings) from executed nodes (ADR 0020)
  nodes/validation.py  one validation engine (types, ranges, visible_if, columns vs data, constraints; ADR 0025)
  graph/propagation.py columns reaching a node without running analyses (manifest `columns` rules + cache)
  stats/predict.py + roc.py  logistic Predict mode (scikit-learn Pipeline, CV, DeLong AUC CI; ADR 0026)
  project/migrations.py + node_migrations.py  per-node-version parameter migrations, idempotent (ADR 0023)
  codegen/inspect.py   code inspector: verbatim impl + helpers, equivalent/standalone code, deps, explanation,
                 parameter lines; manifest `equivalence` claims (ADR 0024); nodes/custom.py "Edit as custom node"
knowledge/      methods, assumptions, pitfalls, glossary.<lang> YAML · templates/  *.sflow on the home screen
hub/            StatFlow Hub index (hub/index.json) of official workflow packages; installed copies live in
                <user data>/hub (core/statflow_core/hub: search, install with node/version checks)
toolboxes/<tb>/nodes/<node>/{node.yaml,impl.py,i18n/}   manifests + impls + fr/ar texts (plugins: same layout)
toolboxes: io (6 readers) · prep (14) · explore (5) · stats (20) · survey (5) · viz (4) — 54 nodes
sample_data/    students.csv (Appendix B generator, unchanged, seed 2027), survey.csv
tests/          unit/, reference/ (YAML cases vs R/textbook values), guide_eval/ (50 scenarios),
                parity/ (generated Python/R code vs engine, cases.yaml; R runs when installed)
apps/web/e2e    Playwright simplicity-contract tests (starts engine :8765 + Vite :5173, reuses running ones)
scripts/        release/ (PyInstaller sidecar, post-release, licences), sample_data/, docs/
docs/           MkDocs Material site + plans/, decisions/ (ADRs), research/, design/
```

Data flow: UI → `POST /api/workflow/run` (whole workflow JSON) → executor topologically sorts, hashes each
node `SHA-256(type‖version‖canonical(params)‖file fingerprints‖parent hashes)`, returns cached outputs for
unchanged hashes, runs the rest, returns JSON previews (tables: first 100 rows; charts: Vega-Lite specs).

Sidecar protocol (ADR 0004): `statflow-core --port 0 --exit-on-stdin-eof` prints `STATFLOW_READY port=N`;
the shell passes a random `STATFLOW_TOKEN`; the UI gets `{port, token}` via the Tauri command
`backend_info` and sends `X-StatFlow-Token` on every request.

## Commands (Windows, from repo root)
| Task | Command |
|---|---|
| Install deps | `uv sync` · `pnpm install` |
| Engine (dev) | `uv run statflow-core --port 8765` |
| UI in browser (dev) | `pnpm dev` → http://localhost:5173 (talks to the engine on :8765) |
| Desktop (dev) | `pnpm tauri dev` (uses `.venv` Python automatically in debug builds) |
| Python tests | `uv run pytest -q --cov` |
| Python lint | `uv run ruff check . && uv run ruff format --check . && uv run mypy` |
| Web tests/lint | `pnpm --filter web test` · `pnpm --filter web lint` · `pnpm --filter web format` |
| Rust lint | `cd apps/desktop/src-tauri && cargo fmt --check && cargo clippy --all-targets -- -D warnings` |
| Freeze core | `uv run python scripts/release/build_sidecar.py` (includes smoke test) |
| Installer | `TAURI_SIGNING_PRIVATE_KEY=$USERPROFILE/.tauri/statflow-updater.key TAURI_SIGNING_PRIVATE_KEY_PASSWORD=$(cat $USERPROFILE/.tauri/statflow-updater.password) pnpm --filter desktop tauri build` → `bundle/{nsis,msi}` (+ `.sig`; ADR 0022) |
| Release assets | `uv run python scripts/release/post_release.py --tag vX.Y.Z [--publish]` |
| Licences | `uv run python scripts/release/third_party_licenses.py [--check]` |
| Docs | `uv run python scripts/docs/generate_node_reference.py && uv run mkdocs serve` |
| Web e2e | `pnpm --filter web e2e` (first time: `pnpm --filter web exec playwright install chromium`) |
| Docs screenshots | `pnpm --filter web docs:shots` → docs/assets/screenshots/ (Playwright, `apps/web/docs-shots/`); all thesis variants: `THESIS_LANGS=en,fr,ar THESIS_THEMES=light,dark`. A reused dev engine shows the real user folder (custom nodes, templates): for clean figures run an engine with an empty `STATFLOW_DATA_DIR` and point the specs at it with `STATFLOW_ENGINE_URL` |
| Identical-results baseline | `tests/regression/baseline.json` from 167d4cd; regenerate only on purpose (`python -m tests.regression.snapshot`) |
| Multi-agent demo | `uv run python scripts/agents/demo.py --provider off\|ollama [--model M] [--only N]` → docs/research/agents_stage1_demo.md |
| Multi-agent benchmark | `uv run python scripts/agents/benchmark.py --provider off\|ollama [--modes off,single,multi] [--set original\|harder\|all] [--only H01]` → docs/benchmarks/agents_<date>_<provider>.md/.csv (incremental, chunk with `--only`) |
| AI action evaluation | `uv run python scripts/ai_actions/run.py --provider off\|ollama\|openai\|anthropic [--model M] [--no-parser]` → docs/benchmarks/ai_actions.md |
| Guide benchmark | `uv run python scripts/guide_eval/run.py --provider off\|ollama\|anthropic [--model M] [--only S001]` |
| Performance report | `uv run python scripts/metrics/performance.py` → docs/benchmarks/performance.md (needs ~0.4 GB free disk) |
| Reference report | `uv run python scripts/metrics/reference_report.py` → docs/benchmarks/reference_validation.md |
| Parity report | `uv run python scripts/metrics/parity_report.py` → docs/benchmarks/parity.md (R + psych + tidyr) |
| R reference values | `"$LOCALAPPDATA/Programs/R/R-4.6.2/bin/Rscript.exe" scripts/reference/r_reference.R` (base R only) |

Rust is in `%USERPROFILE%\.cargo\bin` (add to PATH in Git Bash: `export PATH="$HOME/.cargo/bin:$PATH"`).
Local Node is 20: keep Vitest 4 / jsdom 26 (Vitest 5 and jsdom 31 need Node 22). CI uses Node 22.
TypeScript is pinned to 6.0 (typescript-eslint supports < 6.1).
R 4.6.2 is installed per-user (development only, to produce reference values; never shipped).
Ollama 0.40 is installed per-user (winget) with `qwen2.5:3b` (1.9 GB) for the Guide benchmark; dev only, never shipped.
OpenCode 2.6.7 is installed per-user at `%LOCALAPPDATA%\Programs\opencode\opencode.exe` (the GitHub release zip;
the npm `opencode-ai` package is still 1.x) and set as `opencode_path` in the guide settings.
Frozen core: node impls load at run time, so libraries they use must be in `HIDDEN_IMPORTS` of
`build_sidecar.py`; `sidecar_entry.py` preloads `scipy.linalg` on the main thread (DLL deadlock, ADR 0012);
`STATFLOW_HANG_DUMP=<s>` dumps stacks of a hanging frozen engine. The dev engine does not reload
`statflow_core` modules — restart it after core changes (toolbox impls reload on each run).

## Conventions
- Conventional Commits; small commits; push at end of session. Tag `vX.Y.Z` triggers `release.yml`.
  Next-phase stage builds: app `0.5.0-N` (MSI needs a numeric pre-release), core `0.5.0aN`, tag `v0.5.0-N`,
  published as a GitHub pre-release (stable link and updater stay on the last regular release).
- Parameters: give new ones `level` (essential/standard/advanced/expert), `impact`, `aliases`, `unit`.
  Check nodes for a method: map it in `guide/assist.py` `CHECK_NODES`; card numbers only from node `values`.
  Look-only options: `affects_cache: false`; add `render(inputs, params, ctx, computed)` to the impl so they
  re-render a cached result (histogram). Heavy nodes: manifest `cost: heavy` (manual run policy waits for ▶).
  Equivalence: claim `exact`/`tolerance` in `equivalence:` only with a matching case in
  `tests/parity/cases.yaml` (meta-test); read parameters as `params["x"]` so the inspector maps lines.
  Changing or removing a parameter → bump the node version and add a migration in `project/node_migrations.py`;
  `tests/regression` must stay green (identical results for existing workflows).
- **Tests first** for statistics; every stats node gets a YAML reference case in `tests/reference/`.
- Nodes raise `NodeError(message, why=, fix=, code=)` — never bare exceptions for user mistakes.
- Analysis nodes return `ctx.report(...)` on a `report_block` port; every quoted number goes in `values`
  (the reference suite reads it). Match R conventions (factor level order, "later-earlier" pairs) and
  state the exact R call in the YAML case; quote YAML ids like `"on"`, `"n"`, and labels with `, : ?`.
- Interpretation text only from `interpretation_template` filled with real outputs (`ctx.interpret(...)`).
  Pass values, not English phrases, so `i18n/{fr,ar}.yaml` templates can re-render them; a translated
  template must use exactly the English variables (`tests/unit/test_node_i18n.py`). New node → add both
  translations and, if no built-in template runs it, a workflow in `tests/unit/i18n_workflows.json`.
- Never hard-code paths; use `statflow_core.paths`. Test with spaces and Arabic/French characters.
- All UI strings in `apps/web/src/i18n/locales/{en,fr,ar}.json` (key parity is tested). Use logical CSS
  (`ms-/me-/ps-/pe-/start/end`) so RTL works.
- `scripts/sample_data/generate_students.py` must stay byte-identical to Appendix B (excluded from ruff).
- Never copy code from reference repos or proprietary software (§2.1). Never invent numbers (§2.3).
- Assistant: anything sent to a model goes through `PrivacyGuard` (tool results via `tool_content`, which
  wraps them in `<data>`); new tools must return metadata only unless the sharing level allows rows.
  Free text from the workflow (node ids, labels) never goes into the system prompt unsanitised.
  Web: dock layout lives in `store/dock.ts` (localStorage), the conversation in project `ui.conversation`
  (saved only with `ui.keepConversation`), the report outline in `ui.report` (`components/ReportTab.tsx`),
  kept multi-agent debates in `ui.debates` (always saved; report appendix via `reports/debates.py`).
  Code workspace: `ui.workspaceId` names the folder `<data>/workspace/<id>`; the OpenCode agent never gets
  "allow always", data files are denied below "full" sharing, hosted models need `opencode_hosted_consent`,
  and only OpenCode ≥ 2.6 (2.x) is accepted (older config formats would ignore the ask rules).
- Node edits from the assistant or typed commands are change sets: never apply them in the backend; the UI
  applies a validated set with `applyChangeSet` (one history step, actor ai/parser/user). Give parameters
  `aliases` (fr/ar words welcome) so the parser understands them; add AI action cases for new behaviour.
- Ask before system-level installs or downloads > 200 MB.

## Decisions (ADRs in docs/decisions/)
0001 package layout · 0002 toolbox/manifest layout · 0003 .sflow v1 JSON · 0004 sidecar protocol ·
0005 Vega-Lite charts with CSP-safe interpreter · 0006 no Arrow in Phase 0 (superseded) · 0007 licence policy ·
0008 own release script instead of tauri-action uploads (exact asset names) · 0009 0.x releases are
"Preview"-labelled normal releases so releases/latest/download works · 0010 three-layer report_block
results · 0011 safe expression language · 0012 Phase 1 dependencies and frozen-build fixes · 0013 Data
Quality Score · 0014 knowledge base + rules engine have the final word · 0015 Flow Guide (tools only,
number grounding, keys in OS keychain) · 0016 reports + code export · 0017 Phase 2 deps + e2e · 0018 discoveries (FDR) · 0019 Academy ·
0020 story + dashboard · 0021 node translations (same template variables as English) ·
0022 signed updater (key outside repo + GitHub secrets; opt-in checks), no code signing yet ·
0023 parameter schema v2 + migrations · 0024 executed and equivalent code (implemented Stage 3) · 0025 validation engine, change
sets, column propagation · 0026 providers and Predict mode · 0027 assistance from executed checks, report
outline, AI drafts marked · 0028 multi-agent Method Advisor · 0029 code workspace: OpenCode as optional external tool over ACP
