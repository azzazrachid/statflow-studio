# Progress

## Data editor - the Data tab as a spreadsheet
Requested 2026-12-22: small data errors should be fixable in place.

| # | Deliverable | Status |
|---|---|---|
| 1 | Backend (`core/statflow_core/data/edit.py`, `/api/data/edit`): cell edits with type coercion, `=formula` cells on their row, add/delete rows and columns, applied to the whole table, saved as a new CSV and returned as a read node | ✅ |
| 2 | Data tab as an editable grid: edit cells, add row, delete row/column, add a column (optionally from a formula), reset, *Save as a new node* (the new data source appears on the canvas) | ✅ |

### Measured results (2026-12-22, developer PC)
| Metric | Result |
|---|---|
| Python tests | 799 passed, 2 skipped (5 in `test_data_edit.py`) |
| Web | Vitest 96 passed (1 editable table); lint, Prettier and `tsc -b` clean |

## Hub and Research phase - StatFlow Hub H1-H2 and StatFlow Research R1
Started 2026-12-22. Plan: `docs/plans/hub-research.md`; ADR 0033.

| # | Deliverable | Status |
|---|---|---|
| 1 | Hub library (`core/statflow_core/hub/`): workflow metadata, official index (7 packages from the templates), search by method/category/keyword, details, install/uninstall with node and app-version checks, `/api/hub` | ✅ |
| 2 | Sidebar section: collapsible Hub with search, categories, badges, details (methods, example data, outputs, missing nodes) and Install/Open/Uninstall | ✅ |
| 3 | Community submission repository and a remote index | Next |
| 4 | StatFlow Research R1: research project model and store (`core/statflow_core/research/`, `/api/research`) - problematique, questions, objectives, hypotheses, variables, references, questionnaire, datasets, analyses, documents, notes; derived stage tracking; one JSON per project | ✅ |
| 5 | Research panel: project list and creation, editable context, variables and references, stage chips, debounced autosave | ✅ |
| 6 | Research R2-R6: assistant, questionnaire designer, analysis integration, document generation, agent and supervisor | Planned |

### Measured results (2026-12-22, developer PC)
| Metric | Result |
|---|---|
| Python tests | 794 passed, 2 skipped (6 in `test_hub.py`, 5 in `test_research.py`) |
| Web | Vitest 95 passed (1 Hub); lint, Prettier and `tsc -b` clean |

## Phase 4 — Evaluation kit and thesis release (v1.0.0) — Stages 1-7: Study Mode, analysis, telemetry, screenshots, open science, release
Started 2026-12-22. Plan: `docs/plans/phase-4.md`; protocol: `docs/study/protocol.md`.

| # | Deliverable | Status |
|---|---|---|
| 1 | Anonymous session model: generated participant code, broad profile bands, condition, set, tasks and questionnaire; JSON per participant under the user data dir | ✅ |
| 2 | Tasks T1-T5 (Set A/B) with their reference nodes, parameters, T4 modification targets and T5 reproduction rule | ✅ |
| 3 | Scores: SUS (Brooke's total, grade on the Sauro & Lewis curved scale), raw NASA-TLX (performance reversed), perceived transparency, comprehension quiz | ✅ |
| 4 | Export: one CSV per participant, merged dataset and data dictionary | ✅ |
| 5 | Texts en/fr/ar in `core/statflow_core/study/i18n/` (consent, profile, task briefs, SUS, TLX, transparency, quiz) | ✅ |
| 6 | Protocol documented in `docs/study/protocol.md` (design, tasks, measures, anonymisation) | ✅ |
| 7 | API (`/api/study`): start/resume, list, load, update, task check (T5 compares the node hashes with the reference template), export | ✅ |
| 8 | Interface: consent and profile, floating task panel with timer and task opener, questionnaires (SUS, NASA-TLX, transparency, quiz), CSV export; Research entry in Settings and the command palette | ✅ |
| 9 | Playwright e2e of the flow (consent → timed task → record; resumed session → questionnaires → export, with an axe scan) | ✅ |
| 10 | Within-participant design: one session per participant and condition, the second condition reusing the profile and consent (the paired analysis the master prompt asks for) | ✅ |
| 11 | Generated study-analysis project (`study_analysis.sflow`): merged data → pivot per outcome → paired t-test + Wilcoxon → Holm over the eight p-values, plus its R script from the code generator | ✅ |
| 12 | Automated pilot: 2 participants × 2 conditions → merged CSV + analysis project that runs end to end (the human pilot remains a user action) | ✅ |
| 13 | Local usage log (`core/statflow_core/telemetry/`): off by default, sanitised events (name + flat small values only), HEART summary, JSONL/CSV export, clear; `/api/telemetry` endpoints | ✅ |
| 14 | Interface: usage-log section in Settings (toggle, counts, export, clear) and events from runs, errors, first result and report/code exports | ✅ |
| 15 | `docs/privacy.md` states exactly what is logged and that nothing leaves the computer | ✅ |
| 16 | Thesis figure set (fig17-fig29) from `apps/web/docs-shots/thesis.spec.ts` at 1920×1080, English set numbered and every language/theme regenerable (`THESIS_LANGS`, `THESIS_THEMES`) | ✅ |
| 17 | How-to page for Study Mode and the usage log, in the docs navigation; privacy pages updated in en/fr/ar | ✅ |
| 18 | Every tutorial link checked against the real screens and commands before listing | ✅ |
| 19 | `CITATION.cff` at 1.0.0 and the citation page with the Zenodo steps (the DOI itself is a user action) | ✅ |
| 20 | JOSS paper draft (`paper/paper.md`) with its bibliography | ✅ |
| 21 | StatFlow-Bench (`bench/statflow-bench/`): 50 scenarios, their datasets, a SHA-256 manifest and CC BY 4.0, rebuilt deterministically | ✅ |
| 22 | ADRs 0030 (Study Mode data model), 0031 (telemetry), 0032 (open science) | ✅ |
| 23 | Version 1.0.0 everywhere (app, core, Tauri, Cargo) and every benchmark page regenerated from real runs | ✅ |
| 24 | `stats.multiverse`: one group comparison under every defensible choice with a stability verdict (reference case against R, fr/ar texts) | ✅ |
| 25 | Reproducibility certificate (`/api/reproducibility/certificate`): per-step re-run comparison, data fingerprints, overall fingerprint, PDF/HTML/Word, Certificate tab in the Export dialog | ✅ |

### Measured results (2026-12-22, developer PC)
| Metric | Result |
|---|---|
| Python tests | 780 passed, 2 skipped (15 in `test_study.py`, 8 in `test_study_api.py`, 3 in `test_study_analysis.py`, 6 in `test_telemetry.py`, 4 in `test_certificate.py`) |
| Web | Vitest 94 passed (3 Study Mode, 1 usage log); Playwright `e2e/study.spec.ts` 2 passed |
| Study analysis | The generated project runs on 4 sessions (2 participants × 2 conditions): 4 pivots, 4 paired t-tests, 4 Wilcoxon tests, Holm over 8 p-values; the R script has `t.test`, `wilcox.test` and `p.adjust` |
| Lint/types | `ruff check .`, `ruff format --check .`, `mypy`, ESLint and Prettier clean; `tsc -b` clean |
| Thesis screenshots | 78 figures captured (13 figures × en/fr/ar × light/dark), 1920×1080, in `docs/assets/screenshots/` |
| StatFlow-Bench | 50 scenarios + 4 datasets + manifest; rebuilding is byte-identical (same manifest SHA-256) |
| Regenerated benchmarks (2026-12-22) | Reference 355/355 (Appendix C 10/10); parity with R 4.6.2: 0 not met; performance on this PC: 1M rows peak 1190 MB, cached re-run 0.028 s; Flow Guide AI off 47/50 (94 %); AI actions AI off 80/83; agents benchmark 62 rows |

### Phase-gate checklist (Appendix G)
- [ ] CI green on Windows, Linux and macOS (**pending** - the release commit is pushed by the user)
- [x] Reference tests 100 % (355/355, Appendix C 10/10) · coverage ≥ 80 % (full suite green)
- [ ] Windows `.exe` + portable zip + SHA256SUMS on the GitHub release; stable link works (**user action**: tag `v1.0.0`)
- [ ] Installed and tested on a clean Windows machine without Python/R (**user action**)
- [x] Docs site updated; the Study Mode how-to has screenshots; privacy pages in en/fr/ar
- [x] README features/roadmap updated with real status only (the roadmap says *built, release pending*)
- [x] Simplicity contract (§5) and ethics checklist (§6.3) reviewed: AI off by default, usage log off by default and local, nothing sent, no sign-up
- [ ] 5-user hallway test notes with SUS ≥ 80 (**user action**; the protocol is in `docs/usability/`)
- [x] `PROGRESS.md`, `CHANGELOG.md`, `CLAUDE.md` and ADRs updated; the tag is **not pushed yet** (user action)

## Next phase — Stage 7: extend and harden, the remaining nodes (implemented after v0.6.0-4)
Completed 2026-12-21 (unpaused after the multi-agent phase). Brief: `STATFLOW_NEXT_PHASE_PROMPT_v2.md` §5.6;
plan: `docs/plans/next-phase.md` Stage 7.

| # | Deliverable | Status |
|---|---|---|
| 1 | `stats.pca` (principal component analysis): correlation/covariance, Kaiser or chosen m, loadings + cutoff, h², scree, scores, KMO/Bartlett checks | ✅ |
| 2 | `stats.kmeans`: standardise, k or silhouette-suggested k, n_init, profiles on the original scale, cluster plot, labelled data | ✅ |
| 3 | `stats.decision_tree`: CART classification, Gini/entropy, depth/split/leaf limits, pruning, class weights, leaf rules, importance, optional hold-out, leakage warning | ✅ |
| 4 | `stats.survival`: KM curves by group with Greenwood bands and medians (CI), log-rank, at-risk table, optional Cox (HR, CI, p, EPV and approximate PH checks) | ✅ |
| 5 | fr/ar texts for all four, a docs page each (generated node reference), an `overfitting` glossary term | ✅ |
| 6 | Reference cases vs R for all four (prcomp, kmeans, rpart, survfit/survdiff/coxph) and parity cases (tree, survival) | ✅ |
| 7 | OpenCode as the assistant's provider (chosen over the direct Anthropic/OpenAI entries), keeping Ollama and AI off | ✅ |
| 8 | `/build <goal>`: a whole workflow (analysis + its check node when the method has one) as one change set with one confirmation and one undo, no model needed; refusals say what is missing | ✅ |
| 9 | §11 test families beyond reference/parity (AI action evaluation for the new nodes, performance, accessibility) and the Advisor recommending the new methods: PCA, k-means, decision tree and survival are in `knowledge/methods.yaml` (new goals *dimension reduction*, *clustering* and *survival*), the planner fills their roles (`variables`, `time`/`event`, `group`, `predictors`) and the Advisor recommends them with their assumption checks | ✅ |

### Measured results (2026-12-21, developer PC)
| Metric | Result |
|---|---|
| Reference values vs R 4.6.2 | PCA exact to 1e-6 (eigenvalues/loadings equal to ~1e-15 after the documented sign convention); k-means inertia 23.738617 = R 23.73862 with identical sizes and silhouette; tree depth-1 accuracy and root split identical to rpart; KM medians + log CIs and the log-rank χ² = 10.1135664809392 identical; Cox hazard ratio within 5 % (Breslow vs Efron ties) |
| Parity | `decision_tree_students` (Python exact, R approximate measured) and `survival_students` (R tolerance 1e-3, log-rank) pass |
| Python tests | 723 passed, 2 skipped (parity cases without R/Python comparison), then the regression snapshot green (13/13) |
| Lint/types | `ruff check .`, `ruff format --check .`, `mypy` clean |
| OpenCode provider | Answered over ACP by the fake ACP server (permission refused, never "allow always"); local model labelled on-PC, hosted model labelled cloud; a missing OpenCode is a clear error. A real OpenCode 2.6 run was not possible on this PC (the installed 1.19.3 is refused by design, ADR 0029) |
| Workflow builder | `/build` on students data: the tutoring question gives Welch's t-test connected to the data node; the logistic question gives logistic regression + its check node with the plan's outcome and predictors; vague or method questions are refused; French summary renders; 5 unit tests |
| Advisor methods (2026-12-22) | PCA, k-means, decision tree and survival listed in `knowledge/methods.yaml` with their checks; new goals *dimension reduction*, *clustering*, *survival*; the planner fills variables, time/event, group and predictors; full suite 736 passed, 2 skipped; `ruff`, `mypy`, `tsc -b` and Vitest (90) clean |

## Multi-agent Method Advisor — Stage 4: benchmark (v0.6.0-4, pre-release)
Completed 2026-12-21. Runner: `scripts/agents/benchmark.py` (modes off/single/multi; incremental CSV,
report regenerated per scenario). Reports: `docs/benchmarks/agents_2026-12-21_off.md` (rules debate,
all 62 scenarios) and `agents_2026-12-21_ollama.md` (paired subset, qwen2.5:3b, multi = fast preset).

| # | Deliverable | Status |
|---|---|---|
| 1 | Harder set H01–H12 (`tests/agents_eval/`, own datasets, seed 2027): repeated measures wide/long, leakage, small skewed groups, ordinal Likert, multiple testing, "prove" causal wording, confounding, rare-outcome logistic, ambiguous paired phrasing, time series, p-hacking wording | ✅ |
| 2 | Scoring: plan (guide_eval `plan_correct`), method (card node vs expected/accepted; empty expected = no method may be recommended), warnings (must-warn ⊆ card warning/unresolved codes; single uses guide pitfalls) | ✅ |
| 3 | Rules-only benchmark on all 50 + harder | ✅ |
| 4 | Paired single-vs-multi with qwen2.5:3b: all 12 harder + S001/S010/S015/S020/S034/S045 | ✅ |
| 5 | Verdict per plan rule (multi stays only if it beats single on method or warnings at acceptable cost) | ✅ — see below |

### Measured results (2026-12-21, developer PC, qwen2.5:3b via Ollama, CPU)
| Metric | Result |
|---|---|
| Rules-only debate, original 50 | plan 94% (47/50), method 94%, warnings 4/6, 0.1 s mean |
| Rules-only debate, harder 12 | plan 75% (9/12), method 50% (6/12), warnings 7/8 |
| Paired (18 scenarios both ran) | method: single 22% (4/18) vs multi 67% (12/18); warnings: single 0% (0/9) vs multi 89% (8/9); mean time 82.5 s vs 100.7 s |
| Multi = rules-only? | **Identical plan/method/warnings on all 18 paired scenarios** (2 model calls each, 1 round, consensus). The measured gain over single comes from the Advisor-gated debate structure, not from model agents overturning the rules with this 3B model |
| Harder-set rules misses | H01 plan phrasing parsed as correlation; H02/H11 recommend a method where none is available (dependence still flagged); H03 leakage not flagged (no such rule yet); H05 Welch chosen over Mann–Whitney for ordinal data; H06 outcome/grouping not recovered; H08 confounded question parsed as predicting tutoring |
| Cost calibration | Balanced-preset debate on H05 exceeded 20 min (killed, no row); fast preset finished H05 in 27.7 s (2 calls). Benchmark multi therefore uses the fast preset auto setup recommends for CPU-only PCs |
| Verdict (generated in report) | Multi beats single on method accuracy and warnings at comparable measured time, so by the Stage 4 rule it stays — as opt-in Preview, not default, because rules-only matches it for free on this model |
| Tests | `test_agents_benchmark.py` 6 new (scoring, merge, verdict, scenario/dataset validity, every expected method exists in the registry) |
| Frozen core | 351 MB uncompressed; smoke test OK (core v0.6.0a4, 48 nodes, cold start 4.70 s); Stage 3 endpoints probed on the frozen engine: `/api/agents/estimate` (1438 prompt tokens measured), `/api/agents/auto-setup` (single/fast/ollama on this 7.7 GB CPU PC), `/api/agents/recommend` (rules, Welch's t-test) |

## Multi-agent Method Advisor — Stage 3: configuration (v0.6.0-4, pre-release)
Completed 2026-12-21. Plan: `docs/plans/multi-agent.md` Stage 3.

| # | Deliverable | Status |
|---|---|---|
| 1 | Modes AI off / single (default) / multi (opt-in); `ai_mode=off` also turns the assistant's model off | ✅ |
| 2 | Presets Fast (methodologist + critical reviewer, 1 round) / Balanced (all model roles, 2 rounds) / Rigorous (3 rounds), output-token caps per preset | ✅ |
| 3 | A model per agent (`agent_models`): own provider/model or rules only; roles sharing a model share one provider instance; keys stay in the keychain | ✅ |
| 4 | Auto setup from hardware + preference (private/balanced/quality): CPU-only PCs stay single-mode with Fast preset, cloud suggested but never chosen without a key; coding-agent suggestion (`opencode/deepseek-v4.1-flash-free`, or the local Ollama model when private) | ✅ |
| 5 | Estimate (`POST /api/agents/estimate`): prompt tokens measured from a real round-1 prompt (chars ÷ 4) or a typical fallback, Econometrician included only when a design sign is present; time from this PC's measured seconds/call (`agent_stats.json`, one record per debate per model) else stated defaults; USD only from published prices, else unknown | ✅ |
| 6 | `/debate` follows the saved mode; rules-only cards carry `mode_note` (`multi_off` / `ai_off`); per-role usage (`agents`) in the debate answer | ✅ |

### Measured results (2026-12-21, developer PC)
| Metric | Result |
|---|---|
| Python tests | 702 passed, 1 skipped (full suite; `test_agent_config.py` 15 new) |
| Web | Vitest 90 passed; lint clean; Playwright `e2e/agents-config.spec.ts` 2 passed on the real engine (mode note, auto setup, estimate) |
| Lint/types | `ruff check .`, `ruff format --check .` and `mypy` all clean |
| Identical results | full reference/regression suites green within the 702 (no node changed) |
| Not done | Installer measurement (the release workflow builds it); frozen engine measured below under Stage 4 |

## Multi-agent phase — code workspace with the optional OpenCode agent (v0.6.0-3, pre-release)
Started 2026-12-20 (the user asked for the best decision for low-RAM PCs and suggested OpenCode); completed
2026-12-21. Done ahead of Stage 3 at the user's request; ADR 0029 accepted.

| # | Deliverable | Status |
|---|---|---|
| 1 | Code tab: editor, Python console (own process, idle stop), R through the user's Rscript, variables, plots, workspace files | ✅ |
| 2 | Load the table of any executed node into the console (cached results reused) | ✅ |
| 3 | Save code as a custom node: chosen constants become parameters, random seed | ✅ |
| 4 | OpenCode agent over ACP: isolated settings, every change and command approved (no "always"), data files blocked below "full", consent for hosted models (withdrawable), data terms per model, version gate ≥ 2.6 | ✅ |
| 5 | matplotlib in the desktop engine (Agg only) so console plots work in the installed app | ✅ |
| 6 | Tutorial with screenshots, ADR 0029 implementation notes | ✅ |

### Measured results (real runs; developer PC 8 cores, 7.7 GB RAM, no GPU)
| Metric | Result |
|---|---|
| OpenCode 2.6.6 memory | 381–551 MB idle, 411–613 MB peak (3 processes) |
| Agent through the StatFlow API, `deepseek-v4.1-flash-free` | approved write + end of turn in 9.4–10.1 s; a second refining edit is asked separately; read of a CSV denied at "metadata" sharing, model said so (no leak) |
| Agent through the UI (Playwright, real OpenCode) | consent → approval card with the file content (relative path) → file listed in the workspace; 35–50 s for the whole test including start |
| Frozen engine | first Python run with a plot 5.5 s; node table loaded (mean 12.202 matches pandas); R sd(1,5,9) = 4; save as node; agent started with 11 models |
| Found and fixed | the user's npm OpenCode 1.19.3 uses another config format (ask rules could be ignored) → refused; colour codes in `--version`; full user path in cards → relative; OpenCode's own default model could bypass consent → model required; "cached" results not offered for loading |
| Python tests | 687 passed, 1 skipped; coverage 89 % (`test_workspace.py` 19 tests, fake ACP server) |
| Web | Vitest 83 passed; lint clean. Playwright 40 tests: new `e2e/workspace.spec.ts` passes (with axe). Two full runs had one timing failure each under memory pressure (node still "Running" after 30 s; assistant offline status), both passed on rerun. Report tests now wait for the report download itself (the export also downloads its script since Stage 6) |
| Installer | setup 112,874,156 bytes (+7.0 MB vs v0.6.0-2: matplotlib); frozen engine smoke test OK, cold start 6.66 s |
| Identical results | `tests/regression` green |

## Multi-agent Method Advisor — Stage 2: debate and recommendation card (v0.6.0-2, pre-release)
Started 2026-12-20 ("continue"); completed 2026-12-20.

| # | Deliverable | Status |
|---|---|---|
| 1 | Up to 3 rounds; stop on agreement / no change / limit; latest message per role counts; Moderator's open points sent to model roles | ✅ |
| 2 | Plan changes proposed with evidence evaluated by the Advisor, checks reported by the Assumption Checker in the next round | ✅ |
| 3 | Streaming endpoint (messages as agents speak), cancel between turns returning a card marked stopped | ✅ |
| 4 | `/debate` in the assistant, recommendation card (method, agreement, checks, warnings, unresolved, for/against, alternatives), Apply as change set, debate collapsed with evidence values | ✅ |
| 5 | Debates kept with the project (`ui.debates`) and reproduced in the report appendix, AI messages marked, en/fr/ar | ✅ |
| 6 | Tutorial with screenshots, Stage 2 demo transcripts | ✅ |

### Measured results (real runs; developer PC 8 cores, 7.7 GB RAM, no GPU)
| Metric | Result |
|---|---|
| Rules-only debates (3 questions, en/fr) | 0.03–0.15 s; 1 round; stopped by consensus |
| qwen2.5:3b, causal question | 3 runs: 1 round in 129 s and in 216 s (4 model calls, consensus); 1 run went 3 rounds in 506 s (12 calls, stopped at the limit, card "disputed", method still Welch's t-test) |
| Problem found in the 3-round run | model agents proposed the t-test and attached an untargeted blocker repeating the computed causal warning → never resolvable. Now read as a warning (recorded on the message); objection codes written as fact refs read as rule ids. Unit test reproduces it; the later run did not produce blockers, so the fix was not exercised by a model run |
| Python tests | 668 passed, 1 skipped; coverage 90 % (18 tests in `test_agents.py`) |
| Web | Vitest 78 passed; lint clean; Playwright: 2 new tests (`e2e/agents.spec.ts`) pass. Full suite: three full runs each had one different timing failure (template run wait, under memory pressure: 0.5 GB free); every failed test passed on rerun |
| Identical results | `tests/regression` green |

## Multi-agent Method Advisor — Stage 1: agent framework (v0.6.0-1, pre-release)
Plan approved 2026-12-20 ("ok"; Stage 7 of the next phase paused); completed 2026-12-20.
Plan: `docs/plans/multi-agent.md`; ADRs 0028 (accepted), 0029 (proposed).

| # | Deliverable | Status |
|---|---|---|
| 1 | Message schema (JSON), evidence references, grounding, one retry then drop; charitable readings recorded | ✅ |
| 2 | Evidence ledger: profile, plan, Advisor options and checks, rule findings, design signs, node results | ✅ |
| 3 | Roles with rules parts (AI off works); Econometrician activated by computed design signs | ✅ |
| 4 | Deterministic Assumption Checker (check nodes / Advisor checks) | ✅ |
| 5 | Moderator: Advisor-gated consensus, majority never enough, plan changes evaluated by the Advisor, warnings / unresolved / unverified alternatives on the card, Apply as change set | ✅ |
| 6 | Model agents over any provider (structured output), privacy guard, facts only | ✅ |
| 7 | `POST /api/agents/recommend`, demo script and real transcripts | ✅ |
| 8 | UI | Stage 2 (no mock UI before then) |

### Measured results (real runs, developer PC: 8 cores, 7.7 GB RAM, no discrete GPU)
| Metric | Result |
|---|---|
| Rules-only debates (sample data, 3 questions, en/fr) | 0.04–0.08 s each; Advisor's method reached with cited evidence; causal question adds the Econometrician and 2 warnings |
| qwen2.5:3b, 4 model roles, causal question | 82–100 s per debate in the last two runs (4 model calls; earlier runs 266–332 s with retries). Early runs, before StatFlow kept method-less positions as information: 2 and then 4 of the 4 model messages rejected. Final run: all 4 accepted, 3 with the method read from the one cited knowledge-base entry; the messages largely repeat each other (see `docs/research/agents_stage1_demo.md`) |
| Majority test | 4 model agents proposing Pearson (red check) do not change the recommendation (Spearman); agreement shown as disputed |
| Python tests | 659 passed, 1 skipped; coverage 90 % overall, 93 % for `guide/agents` (9 new tests in `test_agents.py`) |
| Identical results | `tests/regression` green (no node changed) |
| Frozen core | 333 MB uncompressed; smoke test OK (cold start 7.5 s); `/api/agents/recommend` answered by the frozen engine (6 roles, Welch's t-test, 2 warnings, Apply offered). The first build attempt was stopped by Claude Code for low memory (0.8 GB free) and rerun |

## Next phase — Stage 6: statistical assistance and reports (v0.5.0-6, pre-release)
Started 2026-12-20 after "continue" on the Stage 5 summary; completed 2026-12-20.

| # | Deliverable | Status |
|---|---|---|
| 1 | Appropriateness checks through executed check nodes: `stats.logistic_checks` (outcome balance, EPV, separation, VIF, missing, Box–Tidwell, Cook's distance, independence) with an R reference case; other methods use their own assumption checks; green/amber/red/grey card; Advisor view; alternatives labelled "in the knowledge base" / "not in knowledge base"; no silent changes; optional `add_node` change set | ✅ |
| 2 | Workflow explanation between nodes (rows/columns before → after) | ✅ |
| 3 | Troubleshooting ("Why is my regression failing?"): error, cause, fix, upstream causes, reset of out-of-range settings as a change set | ✅ |
| 4 | Warnings instead of actions for p-hacking, many uncorrected tests (computed family-wise risk), causal claims (en/fr/ar) | ✅ |
| 5 | Batch consistency ("Apply the APA theme to all charts"): one change set, one confirmation, one Undo; look-only chart theme | ✅ |
| 6 | Report tab: outline (Introduction, Data, Methods, Results, Discussion, References, Appendix), drag and keyboard, author text, Draft with AI (marked until reviewed), saved in the project | ✅ |
| 7 | Automatic methods section (file + SHA-256, prep steps with rows before → after, options, checks, corrections, versions + APA citations); APA-numbered tables and figures; docx/PDF/HTML | ✅ |
| 8 | Reproducibility appendix (steps, workflow diagram, non-default settings, data hashes, session, script name + SHA-256 written next to the report); AI-assistance statement | ✅ |
| 9 | AI drafts check claims (directions), not only numbers | Open: numbers are grounded; qwen2.5:3b reversed a group direction with correct numbers. Drafts stay marked until reviewed; the UI and docs say so |

### Measured results (real runs, developer PC: 8 cores, 7.7 GB RAM, no discrete GPU)
| Metric | Result |
|---|---|
| Acceptance: "Is logistic regression appropriate?" | AI off, customer churn template: 8 checks computed (7 green, 1 grey: independence needs a cluster column), knowledge-base view, "Nothing was changed", no change set until *Add these checks* is confirmed; unit, AI action (H01, H02) and Playwright tests |
| Acceptance: Word report | generated in en/fr/ar with outline, methods, numbered tables/figures and appendix (unit tests open the .docx and count tables and pictures); HTML export from the Report tab in Playwright |
| R reference: `node_logistic_checks_mtcars` | n 32, events 14, EPV 4.67, VIF (mpg 5.77, hp 2.52, wt 4.05), Box–Tidwell p (.415, .186, .157), max Cook's D 6.49 — match R 4.6.2 |
| AI action evaluation, AI off | 80/83 passed; correct node 95.1 %, parameters 95.1 % (100 % / 100 % on the 58 of 61 answered); 0 unauthorized; ambiguous asked 100 %; questions, assistance and warnings left alone 100 % |
| Local model + parser (qwen2.5:3b via Ollama, CPU) | 83/83 passed; 0 unauthorized |
| AI draft, real run (qwen2.5:3b) | 0 ungrounded sentences in 2 drafts (35 numbers checked); one draft reversed which group scored higher (see #9) |
| Python tests | 650 passed, 1 skipped; coverage 90 % (17 in `test_stage6.py`, 11 new report tests) |
| Identical results | `tests/regression` green (chart theme is look-only; no node version changed) |
| Web tests | Vitest 74 passed (4 new); Playwright e2e 37 passed (3 new, axe scans of the checks card and the Report tab) |
| Frozen core | 333 MB uncompressed; smoke test OK (cold start 7.7 s); a report exported by the frozen engine has the workflow diagram (drawn with Pillow: matplotlib is not in the frozen build), numbered figures, SHA-256, settings table, AI-draft marking and the script |

## Next phase — Stage 5: node interaction (v0.5.0-5, pre-release)
Started 2026-12-20 after "continue" on the Stage 4 summary; completed 2026-12-20.

| # | Deliverable | Status |
|---|---|---|
| 1 | `@` / `#` / `/` references with autocomplete (fuzzy, keyboard, hover outlines the node), stable ids, duplicate labels told apart; natural phrases in en/fr/ar | ✅ |
| 2 | Resolver: never guesses — a phrase that fits several nodes gives a question with a button per node | ✅ |
| 3 | Context tools `get_workflow`, `get_node`, `propose_changes`; the model can change only referenced nodes and can no longer set parameters of existing nodes directly | ✅ |
| 4 | Change sets validated as a whole (stale, unknown, invalid, not referenced, structural), implied mode switches, impact levels, rows before/after for data changes | ✅ |
| 5 | Diff cards: Apply (second confirmation for data and structure), Edit (re-validated), Reject, Undo; one history step with actor; "apply the same to the other …" offer; optional auto-apply for cosmetic changes | ✅ |
| 6 | Deterministic alias/unit parser (numbers, %, fractions, negations, options in three languages, colour names, quoted text); declines when partly understood | ✅ |
| 7 | Slash commands `/explain`, `/check-assumptions`, `/suggest-next`, `/fix-issues`, `/describe-data`, `/report`, `/undo` | ✅ |
| 8 | `tests/ai_actions/` 72 cases (≥ 60) + `scripts/ai_actions/run.py` | ✅ |
| 9 | Flagship examples with a cloud model | Not run: no cloud API key on the development PC (the run script supports `--provider anthropic` and `openai`) |

### Measured results (real runs, developer PC: 8 cores, 7.7 GB RAM, no discrete GPU)
| Metric | Result |
|---|---|
| AI action evaluation, AI off (parser) | 69/72 passed; correct node 94.8 %, parameters 94.8 % (100 % / 100 % on the 55 of 58 it answered); 0 unauthorized; ambiguous asked 100 %; questions left alone 100 %. Declined A14, A15, D08 (plain language) |
| Local model + parser (qwen2.5:3b via Ollama, CPU) | 72/72 passed; correct node 100 %, parameters 100 %; 0 unauthorized; ambiguous asked 100 %; the three cases the parser declines solved by the model in 16–41 s |
| Local model alone (`--no-parser`) | 44/72 passed; correct node 60.3 %, parameters 51.7 % (100 % / 85.7 % on the 35 it answered); 0 unauthorized; ambiguous asked 100 %. Both flagship examples fail with the 3B model alone (C01: colour and grid right, bins missed). An earlier run of the same model, before the prompt changes of this stage, gave 54/72: runs of a 3B model vary |
| Flagship examples | pass with AI off and with the local model + parser, in the unit tests, the evaluation, Playwright and on the frozen engine |
| §11 gates (AI off and local + parser) | 0 unauthorized ✅, ambiguous ≥ 90 % ✅, node ≥ 95 % and parameters ≥ 90 %: ✅ with the local model + parser, ✅ on answered cases with AI off (94.8 % overall, because 3 plain-language cases are declined) |
| Python tests | 622 passed, 1 skipped; coverage 90 % (31 new tests in `test_node_interaction.py` and `tests/ai_actions`) |
| Identical results | `tests/regression` green (aliases are metadata; no node version changed) |
| Web tests | Vitest 70 passed (12 new); Playwright e2e 34 passed (3 new, incl. an axe scan of the diff card) |
| Frozen core | 333 MB uncompressed; smoke test OK (cold start 7.6 s); parser change set and `/api/changes/validate` answered by the frozen engine |

## Next phase — Stage 4: assistant and providers (v0.5.0-4, pre-release)
Started 2026-12-19 after "continue" on the Stage 3 summary; completed 2026-12-20.

| # | Deliverable | Status |
|---|---|---|
| 1 | Bottom dock: Assistant, Results, Data ("preview of N of M rows"), Issues (Go to node / Fix / Run again), History; resizable, Ctrl+J, Ctrl+L, size remembered; Beginner / Analyst / Expert layouts | ✅ |
| 2 | Report tab in the dock | Waits for Stage 6 (hidden, no mock) |
| 3 | Model bar: provider, model, status dot, local/online, context window, tools/structured badges, active mode | ✅ |
| 4 | OpenAI-compatible provider (SSE streaming, tool calls, key per provider in the keychain); Ollama and Claude streaming; capabilities from the servers | ✅ |
| 5 | Tool / JSON / parser modes with automatic fallback | ✅ |
| 6 | Errors with codes and fix actions (open settings, use a local model, retry) | ✅ |
| 7 | Sharing levels per project (metadata / 20 rows asked once per session / full with cloud warning) | ✅ |
| 8 | PII masking for anything leaving the computer, with a report; prompt-injection guard (`<data>` wrapping, escaping, flagging) | ✅ |
| 9 | Token budget; conversation history; grounded sentence streaming; Stop; selected-node context; clickable node references | ✅ |
| 10 | Conversation kept per project on request, exportable, deletable | ✅ |
| 11 | Hardware detection (RAM, NVIDIA VRAM), model fit hints, exact Ollama download size before a confirmed pull with progress | ✅ |
| 12 | VRAM on non-NVIDIA graphics cards | Open: reported as "none detected" rather than guessed |

### Measured results (real runs, developer PC: 8 cores, 7.7 GB RAM, no discrete GPU)
| Metric | Result |
|---|---|
| Python tests | 591 passed, 1 skipped; coverage 90 % (47 new tests in `test_assistant.py`) |
| PII leak test | a personal CSV (names, emails, phones, addresses) sent to a recorded cloud provider at sharing level *sample*, with history: 0 personal values in anything sent |
| Acceptance: switch provider keeps the conversation; AI-off works | unit (same history sent to both providers, workflow unchanged) and e2e (AI off → unreachable Ollama: both questions kept, rules answer, fix button) |
| Local model, real run (qwen2.5:3b via Ollama, CPU) | status probe 58–125 ms; context 32,768 and tool support read from `/api/show`; streamed turn through `/api/guide/ask/stream` 45 s; benchmark scenario S001 75.6 s (committed Stage 2 run: 106 s) |
| Identical results | `tests/regression` green; Guide benchmark with AI off: same outcomes for all 50 scenarios as the committed report |
| Web tests | Vitest 58 passed; Playwright e2e 31 passed (incl. axe scans of every dock tab in light, dark and Arabic) |
| Web bundle | main chunk 784 KB (250 KB gzip) |
| Frozen core | 333 MB uncompressed; smoke test OK (cold start 5.1 s); keychain, hardware, issues and streaming endpoints answered by the frozen engine |

## Next phase — Stage 3: code transparency (v0.5.0-3, pre-release)
Started and completed 2026-12-19, after "continue" on the Stage 2 summary.

| # | Deliverable | Status |
|---|---|---|
| 1 | Executed code = node `impl.py` + imported StatFlow helpers, verbatim, with bound settings and SHA-256 (also in the frozen build) | ✅ |
| 2 | Equivalent Python and R code with equivalence badges (exact / tolerance / approximate / not verified / not available) | ✅ |
| 3 | Standalone script (relative data path, seed, upstream steps, session info) | ✅ |
| 4 | Dependencies (installed versions, licences, citations) and deterministic explanation (en/fr/ar) | ✅ |
| 5 | Monaco inspector (lazy chunk), copy, download, parameter-to-code highlighting, live debounced refresh | ✅ |
| 6 | `tests/parity/` with a meta-test (every claim has a case) and a CI job with R | ✅ |
| 7 | Edit as custom node (copy in user toolbox, edit, save, recompute) | ✅ |
| 8 | AI rephrasing of the explanation (optional in the brief) | Not done |
| 9 | Parity cases for the remaining nodes (describe, dates, join, pivot wider, EFA, readers other than CSV, charts other than the histogram) | Open: shown as *Not verified yet* |

### Measured results (real runs, developer PC)
| Metric | Result |
|---|---|
| Python tests | 544 passed, 1 skipped (a case with no R comparison); coverage 90 % |
| Parity | 46 cases, 91 script runs (Python 3.12 + R 4.6.2), every claim met; largest differences: logistic R SE 1.8e-7 / p 7.2e-7 (glm tolerance), power R 2.7e-6 (`power.t.test`), power Python 1.7e-8; all others ≤ 1e-12 |
| Parity suite run time | 48 s (scripts run in parallel) |
| Code view response | logistic regression ~100–140 ms after the first request (first ~2 s: imports, warmed at start-up) |
| Acceptance: change test size | executed settings, equivalent Python/R and standalone code all update (e2e `code.spec.ts`) |
| Identical results | `tests/regression` green (only templates changed; hashes unaffected) |
| Web tests | Vitest 51 passed; Playwright e2e 25 passed (incl. axe scans of the inspector in light, dark, Arabic) |
| Web bundle | main chunk unchanged; Monaco chunk 2.9 MB (733 KB gzip), loaded on demand |
| Frozen core | 333 MB uncompressed; smoke test OK; code view served by the frozen engine (helpers from `core_src/`) |

## Next phase — Stage 2: node redesign (v0.5.0-2, pre-release)
Started and completed 2026-12-19, after "continue" on the Stage 1 summary.

| # | Deliverable | Status |
|---|---|---|
| 1 | Inline essentials on nodes (summary when unselected, widgets with field checks when selected) | ✅ |
| 2 | Status badges incl. duration, up to date, changed (stale), waiting, warnings | ✅ |
| 3 | Typed coloured ports; refused connections explained | ✅ |
| 4 | Provenance markers (user / AI, when), saved in projects, not hashed | ✅ |
| 5 | Compact / standard / expanded nodes; editable node names | ✅ |
| 6 | Run policy auto / manual (declared `cost: heavy` or > 100,000 rows), ▶ per node | ✅ |
| 7 | Cosmetic re-render without recompute (`affects_cache: false` + `render()`, histogram) | ✅ |
| 8 | Logistic regression Predict mode (scikit-learn pipeline, DeLong CI, leakage test) | ✅ |
| 9 | `</>` code button on nodes | Done in Stage 3 |
| 10 | Canvas tools from brief §5.2 (auto-layout, align, groups, sticky notes, Ctrl+F), cancellable long runs | Not in the Stage 2 plan; open |

### Measured results (real runs, developer PC)
| Metric | Result |
|---|---|
| Python tests | 443 passed; coverage 90 % |
| Reference values | 273 / 273 pass (Appendix C 10 / 10) |
| DeLong AUC / SE vs base R (mtcars, with and without ties) | equal (AUC rel. 1e-9, SE rel. 1e-6) |
| Unpenalised Predict coefficients vs statsmodels | equal within 1e-4 relative |
| Python export of Predict mode | AUC, balanced accuracy, Brier equal to 4 decimals (split and CV) |
| Identical results | `tests/regression` green: Explain mode and all existing workflows unchanged |
| Web tests | Vitest 48 passed; Playwright e2e 20 passed (incl. axe scans) |
| Frozen core | 322 MB uncompressed (scikit-learn 14 MB); smoke test OK; Predict mode run in the frozen engine |

## Next phase — Stage 1: schema and validation foundation (v0.5.0-1, pre-release)
Brief: `STATFLOW_NEXT_PHASE_PROMPT_v2.md`. Plan: `docs/plans/next-phase.md` (Stage 0 approved 2026-12-19).
Started and completed 2026-12-19.

| # | Deliverable | Status |
|---|---|---|
| 1 | Schema v2 fields (levels, impact, aliases, unit, step, affects_cache, colour, constraints, column rules), ADR 0023 | ✅ |
| 2 | One validation engine: inspector endpoint, executor pre-check, Flow Guide `add_node`/`set_parameters` (ADR 0025) | ✅ |
| 3 | Node `version` + idempotent migrations at run, export and project open | ✅ |
| 4 | Column propagation before the first run (`/api/workflow/columns`) | ✅ |
| 5 | Ports: Read CSV, Histogram v2 (with migration), Describe, t-test, logistic regression | ✅ |
| 6 | UI: field-level messages (en/fr/ar), colour picker, four levels | ✅ |
| 7 | Existing workflows give identical results (`tests/regression/`, baseline from 167d4cd) | ✅ 13 / 13 workflows |
| 8 | "History transactions" from the brief's stage table | Stage 5 (change sets), as planned in `docs/plans/next-phase.md` |

### Measured results (real runs, developer PC)
| Metric | Result |
|---|---|
| Python tests | 430 passed; coverage 90 % |
| Reference values | 273 / 273 pass (Appendix C 10 / 10); new cases: Describe 90 % CI, logistic 90 % Wald OR intervals |
| Identical results | 9 templates + 3 i18n workflows: same numbers, tables and sentences as before the phase |
| Web tests | Vitest 44 passed; Playwright e2e 18 passed (incl. axe scans) |

## Phase 3 — Delight, learning, polish (v0.4.0)
Started and completed 2026-12-19 (target: April 2027). Plan: `docs/plans/phase-3.md`.

| # | Deliverable | Status |
|---|---|---|
| 1 | Discoveries (exploratory, BH across all tests, ≤ 3 shown, "Analyse properly") | ✅ |
| 2 | Session summary and first-result celebration | ✅ |
| 3 | Personal templates + gallery of 8 | ✅ |
| 4 | Academy: 20 missions checked on the real workflow, mastery, Teach-me illustrations | ✅ |
| 5 | Story Mode (lite) with audience switch and HTML export | ✅ (Preview) |
| 6 | Dashboard Builder (lite) with misleading-chart warnings | ✅ (Preview) |
| 7 | i18n: node names, parameter labels, help and result sentences in fr/ar (47 nodes, ADR 0021); docs site home/download/quick start/privacy in fr/ar | ✅ |
| 8 | Polish: accessibility (axe WCAG 2.1 AA in e2e, 0 serious issues) ✅, copy chart/table ✅, report themes ✅, classic menus ✅, 100k/1M-row timings ✅ ([report](docs/benchmarks/performance.md)) | ✅ |
| 9 | Auto-update (Tauri updater, signed `latest.json`, opt-in checks; code signing unavailable, ADR 0022) | ✅ (end-to-end update test after v0.4.0 → next release) |

### Measured results (all from real runs on the developer PC, i5-1135G7, 7.7 GB RAM)
| Metric | Result | Target |
|---|---|---|
| Reference values | 266 / 266 pass (Appendix C 10 / 10 exact) | 100 % |
| Python tests | 388 passed; coverage 90 % | ≥ 80 % |
| Web tests | Vitest 41 passed; Playwright e2e 17 passed (incl. 4 axe WCAG 2.1 AA scans: 0 serious/critical) | — |
| Translations | 47 / 47 nodes in fr and ar; every result template renders in both from a real run | 100 % |
| Performance, 1 000 000 × 50 CSV | import 1.7 s · preview 0.25 s · 6 analysis nodes 16.1 s · cached re-run 0.001 s · peak 1.1 GB ([report](docs/benchmarks/performance.md)) | usable on 8 GB |
| Performance, 100 000 × 50 CSV | import 0.17 s · 6 analysis nodes 2.8 s · response 0.46 MB | — |
| Runtime dependency licences | 58 Python + 122 npm packages, 0 problems | 0 |
| Frozen core | 313 MB uncompressed; smoke test: 16 nodes + 9 templates + Guide + reports OK; cold start to first answer 6.3 s; fr/ar texts served by the frozen engine | — |
| Signed update artifacts | local signed build wrote `…-setup.exe.sig`; `latest.json` generated from it | — |

### Release verification (v0.4.0, built by GitHub Actions)
- Release "StatFlow Studio v0.4.0 (Preview — Phase 3)": https://github.com/azzazrachid/statflow-studio/releases/tag/v0.4.0
- Assets: setup.exe 99.0 MB, stable-name copy, MSI 138.7 MB, portable zip 136.4 MB, SHA256SUMS.txt,
  `latest.json` (all < 200 MB). `releases/latest/download/StatFlow-Studio-Setup-x64.exe` and
  `…/latest.json` answer 200; the manifest names v0.4.0, the tag's setup `.exe` and a 448-character signature.
- Downloaded setup `.exe`: SHA-256 matches `SHA256SUMS.txt`.
- CI on the release commit green (CI, CodeQL); release workflow green, update artifacts signed with the
  GitHub secret key; docs site deployed (performance page online).

### Phase-gate checklist (Appendix G)
- [x] CI green on Windows, Linux and macOS (all jobs, incl. Playwright e2e and axe checks)
- [x] Reference tests 100 % (266/266, Appendix C 10/10) · coverage ≥ 80 % (90 %)
- [x] Windows `.exe` + portable zip + MSI + SHA256SUMS + `latest.json` on the GitHub release; stable links verified
- [ ] Installed and tested on a clean Windows machine without Python/R (**pending — user action**)
- [x] Docs site updated, now also in French and Arabic (home, download, quick start, privacy); ADRs 0018–0022
- [x] README features/roadmap updated with real status only
- [ ] SUS ≥ 80 with 5 users (gate of Phase 3) — protocol in `docs/usability/` (**user action**)
- [x] `PROGRESS.md`, `CHANGELOG.md`, `CLAUDE.md`, ADRs updated

**§6.3 ethics:** no telemetry; update checks only on request or opt-in (off by default) and installed only
after consent; celebration can be switched off and respects reduced motion; Academy rewards understanding
on the real workflow, never running more tests; Discoveries are labelled exploratory and FDR-controlled.

### Not done / open (carried forward)
- **SUS ≥ 80 with 5 users** and the questionnaire usability gate — **user action**.
- Clean-machine installation test — **user action**.
- Authenticode code signing — no certificate (ADR 0022); SmartScreen instructions stay on the download page.
- End-to-end auto-update can only be exercised from v0.4.0 to the next release.
- Engine restart after a crash (not implemented; reported as not measured in the performance report).
- Report headings, table labels and chart titles are still English; numbers keep the dot decimal.

## Phase 2 — Guidance, surveys and reports (v0.3.0)
Started 2026-12-18, completed 2026-12-19 (target: March 2027). Plan: `docs/plans/phase-2.md`.

### Deliverables
| # | Deliverable | Status |
|---|---|---|
| 1 | Knowledge base (`knowledge/*.yaml`), deterministic Method Advisor with traffic lights, Pitfall guardian | ✅ |
| 2 | Planner (AI off) en/fr/ar → editable plan card; questionnaire goal | ✅ |
| 3 | Flow Guide: tools with schemas, approval, providers off / Ollama / Claude key in keychain, number grounding + interception log | ✅ (Preview) |
| 4 | Survey toolbox (read survey, reverse, scale score, α/ω, EFA) validated against R `psych`; `stats.adjust_p` | ✅ |
| 5 | Reports Word/HTML/PDF (Arabic RTL) and code export Python/R/Quarto (scripts executed in tests) | ✅ |
| 6 | UI: journey bar, home + templates + continue, wizard, palette Ctrl+K and `/`, history, Guide panel, glossary, AI settings, export dialog | ✅ |
| 7 | Guide benchmark (50 scenarios) + Playwright e2e in CI + usability protocol | ✅ (human sessions pending) |
| 8 | ADRs 0014–0017, docs (how-tos, privacy, node reference) | ✅ |
| 9 | Local opt-in telemetry log | ❌ → Phase 3 |

### Measured results (all from real runs on the developer PC)
| Metric | Result | Target |
|---|---|---|
| Reference values | 266 / 266 pass (Appendix C 10 / 10 exact; 27 per-node cases incl. 6 survey cases vs R `psych`) | 100 % |
| Python tests | 231 passed; coverage 89 % | ≥ 80 % |
| Web tests | Vitest 28 passed; Playwright e2e 4 passed | — |
| ≤ 6-click comparison (Playwright) | **5 clicks**; time to first value 2.8–6.4 s (dev build) | ≤ 6 · < 90 s |
| Questionnaire gate path (Playwright, automated) | raw file → Guide → Word: 6 clicks, 11.6 s | human < 15 min |
| Flow Guide benchmark, AI off | plan 47/50 (94 %), method 49/50, explanation 49/50, warnings 5/6, 0 ungrounded numbers, mean 78 ms ([report](docs/benchmarks/guide_eval_2026-12-19_off.md)) | — |
| Flow Guide benchmark, Ollama qwen2.5:3b (CPU) | plan 36/50 (72 %), method 27/50 (54 %), explanation 1/50, warnings 0/6; median 64 s per question on CPU ([report](docs/benchmarks/guide_eval_2026-12-19_ollama.md)) — the 3B model is far weaker than the rules alone | — |
| Flow Guide benchmark, Claude | not run (no API key on the developer PC) | — |
| Runtime dependency licences | 58 Python + 120 npm packages, 0 problems | 0 |
| Frozen core | 312 MB uncompressed; smoke test: 16 Phase 1 nodes + 3 templates + Guide + keychain + docx/html/pdf/code exports OK; cold start to first answer 10.8 s (first run after build) | — |

### Release verification (v0.3.0, built by GitHub Actions)
- Release "StatFlow Studio v0.3.0 (Preview — Phase 2)": https://github.com/azzazrachid/statflow-studio/releases/tag/v0.3.0
- Assets: setup.exe 98.1 MB (93.6 MiB), stable-name copy, MSI 137.7 MB, portable zip 135.4 MB, SHA256SUMS.txt
  (all < 200 MB). The `releases/latest/download/StatFlow-Studio-Setup-x64.exe` link answers 200.
- Downloaded portable zip: checksum OK; its `statflow-core.exe` passes the full sidecar smoke test (16
  Phase 1 nodes, 3 templates, Guide, keychain backend, docx/html/pdf/code). Start to first answer: 25.9 s on
  the first launch after unzipping, 8.1 s on the second (measured while the Ollama benchmark used the CPU).
- CI on the release commit: all jobs green (Python ×3 OS, Web ×3 OS, End-to-end, Desktop, Licences,
  Secret scan), Docs and CodeQL green.

### Phase-gate checklist (Appendix G)
- [x] CI green on Windows, Linux and macOS (all jobs, incl. Playwright e2e)
- [x] Reference tests 100 % (266/266, Appendix C 10/10) · coverage ≥ 80 % (89 %)
- [x] Windows `.exe` + portable zip + MSI + SHA256SUMS on the GitHub release; stable link verified
- [ ] Installed and tested on a clean Windows machine without Python/R (**pending — user action**)
- [x] Docs site updated (how-tos for the Guide, questionnaires, reports; privacy; ADRs)
- [x] README features/roadmap updated with real status only
- [x] ≤ 6-click comparison test (5 clicks) and < 90 s TTFV — Playwright in CI
- [ ] Usability gate with real non-experts (< 15 min questionnaire → Word) — protocol ready (**user action**)
- [x] `PROGRESS.md`, `CHANGELOG.md`, `CLAUDE.md`, ADRs 0014–0017 updated

**§5 simplicity contract, Phase 2 status:** 1 one-screen start ✅ (home: open / sample / template + continue)
· 2 drag & drop ✅ · 3 ask in own words ✅ (en/fr/ar, AI off) · 4 plain language ✅ (answer first, glossary
tooltips) · 5 smart defaults ✅ · 6 undo ✅ (history with restore, AI actions included) · 7 never a dead end ✅
(plan card, alternatives, pitfall fixes, friendly fallback) · 8 keyboard ✅ (Ctrl+K, `/`) · 9 installation 🟡
(unsigned, ≈ 94 MiB) · 10 five-second rule — usability sessions pending.

**§6.3 ethics:** AI off by default; metadata only; keys in the OS keychain; no telemetry; numbers grounded.

### Not done / open (carried forward)
- **Usability gate with real non-experts** (`docs/usability/questionnaire-gate.md`) — protocol ready, the
  scripted path passes; sessions with 3–5 people are a **user action**.
- Clean-machine installation test — **user action** (as in Phases 0–1).
- Local opt-in usage log; analysis sentences in French/Arabic; Story Mode, dashboards → Phase 3.
- The plan named an OpenAI-compatible cloud provider; StatFlow ships Claude (own key) and Ollama instead.


## Phase 1 — Data and classical statistics core (v0.2.0)
Started and completed 2026-12-18 (target: February 2027). Plan: `docs/plans/phase-1.md`.

### Deliverables
| # | Deliverable | Status |
|---|---|---|
| 1 | Connectors: CSV, Excel, SPSS (labels, measurement levels), Stata, Parquet, SQLite (read-only) | ✅ |
| 2 | Data dictionary, measurement levels carried through the graph, Data Quality Score with fix nodes | ✅ |
| 3 | Prep: filter, select/rename, recode, compute (safe formulas), join, pivot, reshape, missing values, outliers, dates, duplicates, convert types, clean text, sort | ✅ |
| 4 | Stats: descriptives, frequencies, cross-tabs, t-tests (Welch, paired, one-sample), ANOVA + Tukey / Games–Howell, Welch ANOVA, χ² + Cramér's V, Fisher, Pearson/Spearman/Kendall, Mann–Whitney, Wilcoxon, Kruskal–Wallis + Dunn, linear and logistic regression with diagnostics, effect sizes, power | ✅ |
| 5 | Results panel: three layers from `interpretation_template`, APA tables, traffic lights, Use instead, Copy for Word, CSV | ✅ |
| 6 | Reference suite: Appendix C + one R case per stats node; exported benchmark page | ✅ |
| 7 | Charts: bar (CI), box, scatter (trend line) | ✅ |
| 8 | ADRs 0010–0013, docs (assumptions, formulas, node reference), en/fr/ar node names | ✅ |

### Measured results (all from real runs on the developer PC)
| Metric | Result | Target |
|---|---|---|
| **Appendix C thesis analyses** | **10 / 10 exact** (R 4.6.2 to 1e-6 relative and the printed digits) | 10 / 10 |
| Reference values (all cases) | 178 / 178 pass (31 cases) | 100 % |
| Python tests | 138 passed; coverage 90 % | ≥ 80 % |
| Web tests (Vitest) | 22 passed | — |
| Runtime dependency licences | 39 Python + 120 npm packages, 0 problems | 0 |
| Frozen core | 274 MB uncompressed (pyarrow 84 MB, SciPy 68 MB); smoke test: 16 nodes incl. 5 readers and 7 statistics nodes all `done`; cold start to first answer 3.97 s | — |
| UI check (headless Chromium, dev build) | sample → t-test report, ANOVA tables, quality fix insertion, bar/box/scatter charts, Arabic RTL; 0 page errors | — |
| NSIS installer / MSI (local build) | 78.2 MiB / 110.3 MiB (v0.1.0: 30.2 / 39.4 MiB) | < 200 MB |

### Release verification (v0.2.0, built by GitHub Actions)
- CI on the release commit: all jobs green on Windows, Linux and macOS.
- Release workflow smoke test (frozen engine on the CI runner): 16 nodes `done`, cold start to first
  answer 2.65 s.
- Assets: setup.exe 81.9 MB (78.1 MiB), stable-name copy, MSI 115.5 MB, portable zip 113.3 MB, SHA256SUMS.txt.
- Downloaded through `releases/latest/download/StatFlow-Studio-Setup-x64.exe` → SHA-256 matches; silent
  per-user install (upgrade over v0.1.0) exit code 0; engine on 127.0.0.1 after 6.8 s on first launch,
  3.8 s warm; `/api/health` without token → 401; engine exits when the window closes.
- The installed engine read an SPSS file and ran the t-test with the same result as the dev build
  (t(237.54) = −4.38, p < .001, d = −0.53).
- The release was first created as a GitHub pre-release (the script had not been updated for ADR 0009),
  so `releases/latest` still served v0.1.0 → corrected to a normal "(Preview — Phase 1)" release and
  `post_release.py` fixed.

### Issues found and fixed during Phase 1
- R ≥ 4.4 `wilcox.test` uses exact conditional p-values with ties; Appendix C uses the normal
  approximation → R called with `exact = FALSE, correct = TRUE`, documented on the benchmark page.
- R's default `glm` tolerance and `fisher.test`'s `uniroot` tolerance give values off in the 4th–6th digit
  → tight settings in the R script; StatFlow matched the tight values (and Appendix C) from the start.
- Frozen build: SciPy's BLAS DLL deadlocked when loaded from a worker thread → main-thread preload
  (found with a new `STATFLOW_HANG_DUMP` stack-dump switch). `pydoc`/`unittest` exclusions broke pyarrow/SciPy.
- YAML 1.1 read `id: on` as `true` → quoted ids. Node modules not in `sys.modules` broke dataclasses.
- Missing-value warnings showed internal names (`y, g`); `days_between(d, today())` only filled row 1;
  integer df displayed as `291.00`; inserted fix nodes overlapped others — all fixed with tests.

### Not done / open (carried forward)
- Clean-machine installation test (Windows Sandbox not available on the developer PC; needs admin +
  reboot to enable) — **user action**, as in Phase 0.
- Result texts, parameter labels and help are English-only (node names and UI translated) → Phase 3.
- Survey weights (chi-square accepts a frequency weight only), R engine, Method Advisor → Phase 2.
- Polars/DuckDB and 1M-row performance tests → when needed (ADR 0012).
- Node handle hit area (24 px) and Playwright e2e in CI → Phase 2.

### Phase-gate checklist (Appendix G)
- [x] CI green on Windows, Linux and macOS (all jobs)
- [x] Reference tests 100 % (Appendix C 10/10) · coverage ≥ 80 % for core
- [x] Windows `.exe` + portable zip + MSI + SHA256SUMS attached to the GitHub release; stable link verified
- [ ] Installed and tested on a clean Windows machine without Python/R (**pending — user action**)
- [x] Docs site updated (en)
- [x] README features/roadmap updated with real status only
- [x] Simplicity contract (§5) and ethics checklist (§6.3) reviewed (see below)
- [ ] 5-user hallway test notes (from Phase 2)
- [x] `PROGRESS.md`, `CHANGELOG.md`, `CLAUDE.md`, ADRs updated

**§5 simplicity contract, Phase 1 status:** 1 one-screen start ✅ · 2 drag & drop any common data file ✅,
Data Quality Score ✅ · 3 ask in own words 🔜 P2 · 4 plain language ✅ for results (answer first, details on
demand) · 5 smart defaults ✅ (Welch, automatic exact/asymptotic, automatic post hoc) · 6 undo ✅ (fixes
included) · 7 never a dead end ✅ (Use instead, fixes, errors with fix) · 8 keyboard 🟡 (unchanged) ·
9 no installation pain 🟡 (larger download, unsigned) · 10 five-second rule — hallway tests.

**§6.3 ethics:** unchanged — no telemetry, no sign-up, no notifications, open formats; fixes are never
applied silently.

## Phase 0 — Foundations, walking skeleton, GitHub, Windows installer (v0.1.0)
Started and completed 2026-12-18 (target: end of January 2027). Plan: `docs/plans/phase-0.md`.

### Environment (developer PC: Windows 11 Pro build 26300)
| Tool | Version | Notes |
|---|---|---|
| git / gh | 2.54 / 2.102 | gh logged in as `azzazrachid` |
| uv / Python | 0.11.24 / 3.12.13 | Python 3.12 installed by uv (system has 3.11) |
| Node / pnpm | 20.20.2 / 10.34.4 | CI uses Node 22 |
| Rust | 1.100.1 (MSVC) | installed with rustup (user profile) during Phase 0 |
| VS Build Tools | 2026 | C++ workload present |
| WebView2 | 159 | |
| NSIS / WiX | downloaded by Tauri | |
| R / Quarto / Ollama | not installed | not needed before Phase 1–2 |

### Deliverables
| # | Deliverable | Status |
|---|---|---|
| 1 | Environment check and installs | ✅ |
| 2 | Monorepo, AGPL-3.0 + plugin exception, NOTICE, third-party licences, CLAUDE.md, pre-commit | ✅ |
| 3 | Node contract (JSON Schema) + registry (plugin path, broken manifests skipped) | ✅ |
| 4 | Nodes: Read CSV, Describe, Histogram | ✅ |
| 5 | DAG executor with SHA-256 content-hash cache, location-independent | ✅ |
| 6 | FastAPI API with per-launch token | ✅ |
| 7 | React Flow UI: palette, canvas, inspector, previews, undo/redo, en/fr/ar (RTL), light/dark | ✅ |
| 8 | Tauri 2 shell + PyInstaller sidecar + NSIS per-user `.exe` + MSI + portable zip | ✅ |
| 9 | GitHub repo, CI, release workflow, Pages, CodeQL, Dependabot, labels, security settings | ✅ |
| 10 | Sample data (Appendix B, unchanged), README (Appendix A), docs site, research docs, ADRs 0001–0008 | ✅ |

### Measured results (all from real runs on the developer PC)
| Metric | Result | Target |
|---|---|---|
| Python tests | 46 passed; core + toolboxes coverage 91 % | coverage ≥ 80 % |
| Web tests (Vitest) | 14 passed | — |
| Reference validation (Describe vs R, `mtcars$mpg`) | 9 / 9 values pass | 100 % |
| Runtime dependency licences | 27 Python + 120 npm packages, 0 problems | 0 |
| Frozen core (PyInstaller onedir) | 86 MB uncompressed; ready line 1.5 s after spawn (warm) | — |
| NSIS installer / MSI | 30.2 MiB / 39.4 MiB | < 200 MB |
| Install | per-user, no admin rights, silent install exit code 0 | no admin |
| Engine listening after app launch | local build: 6.5 s first launch, ≈ 4.6 s warm; **released CI build: 2.9 s** | < 5 s cold start |
| Engine lifecycle | exits when the window closes **and** when the shell is force-killed | no orphan process |
| Engine exposure | bound to 127.0.0.1; `/api/health` without token → HTTP 401 | — |
| UI smoke test (headless Edge, dev build) | sample data → Describe "in words" visible ≈ 1.6–2.5 s after page load; Histogram, undo and Arabic RTL work; 0 page errors | time to first value < 90 s |

### Release verification (v0.1.0, built by GitHub Actions)
- Downloaded through the stable link `releases/latest/download/StatFlow-Studio-Setup-x64.exe` → SHA-256 matches
  `SHA256SUMS.txt`; silent per-user install exit code 0; window opens; engine on 127.0.0.1 answers 401
  without token; user data in `%LOCALAPPDATA%\org.statflow.studio`; engine exits when the window closes.
- Assets: setup.exe 30 MB, stable-name copy, MSI 39 MB, portable zip 37 MB, SHA256SUMS.txt.
- Website live with a working Download button.

### Deviations from the specification
- **Pre-release flag** (§11.4): GitHub's `releases/latest` ignores pre-releases, which broke the stable
  download link. 0.x builds are published as normal releases labelled "(Preview)" — ADR 0009.
- **CI on macOS**: the macOS *Python* job could not get a runner twice ("not acquired by Runner … capacity
  constraints"); the macOS *Web* job passed. Branch protection requires Windows + Linux checks.

### Issues found and fixed during Phase 0
- cp1252 decoded Arabic (cp1256) files without error → plausibility-scored encoding detection.
- Stale cache when a file was rewritten with the same size within the timestamp resolution → files
  modified in the last 2 s are always re-hashed.
- Install folder and user-data folder were the same (`%LOCALAPPDATA%\StatFlow Studio`) → user data moved
  to `%LOCALAPPDATA%\org.statflow.studio` so uninstall cannot delete uploads.
- *Suggested next → Histogram* from Describe plotted the summary table → summary nodes forward the
  connection to their data source.

### Not done / open (carried forward)
- **Gate test on a clean Windows 10/11 machine (VM or Windows Sandbox) without Python/R** — pending; only
  the developer PC was tested. See `docs/testing/windows-matrix.md`.
- **Cold start**: the very first launch of the local build took 6.5 s (> 5 s target; antivirus scanning
  of a new exe likely); the released build reached the engine in 2.9 s. Phase 1: lazy imports in the core.
- Code signing (SignPath application) and auto-update → Phase 3.
- 5-user hallway test → from Phase 2 (per Appendix G).
- Playwright e2e in CI (≤ 6-click path) → Phase 2; a local headless-Edge smoke test was run instead.
- Node help texts and "in words" summaries are English-only (UI chrome is translated) → Phase 3.
- Node handles are 14 px (Fitts rule asks for a ≥ 24 px hit area) → Phase 2 accessibility pass.

### Phase-gate checklist (Appendix G)
- [x] CI green on Windows (required) and Linux; macOS Web green, macOS Python blocked by GitHub runner capacity
- [x] Reference tests 100 % · coverage ≥ 80 % for core
- [x] Windows `.exe` + portable zip + SHA256SUMS attached to the GitHub pre-release; stable link
- [ ] Installed and tested on a clean Windows machine without Python/R (**pending — user action**)
- [x] Docs site updated (en)
- [x] README features/roadmap updated with real status only
- [x] Simplicity contract (§5) and ethics checklist (§6.3) reviewed (see below)
- [ ] 5-user hallway test notes (from Phase 2)
- [x] `PROGRESS.md`, `CHANGELOG.md`, `CLAUDE.md`, ADRs updated; tag pushed

**§5 simplicity contract, Phase 0 status:** 1 one-screen start ✅ · 2 drag & drop CSV ✅ (other formats P1;
Data Quality Score P1) · 3 ask in own words 🔜 P2 · 4 plain language 🟡 (help texts; glossary tooltips P2) ·
5 smart defaults ✅ · 6 undo ✅ (graph and parameters; time-travel history P2) · 7 never a dead end ✅
(empty states and errors with fix) · 8 keyboard 🟡 (Space, Ctrl+Z/Y/S/O, Delete, ?; Ctrl+K and `/` P2) ·
9 no installation pain ✅ (per-user exe, offline; unsigned) · 10 five-second rule — to be verified in
hallway tests.

**§6.3 ethics:** no guilt/loss messages, no urgency, no notifications, no feeds, no telemetry, no sign-up,
open `.sflow` format, no confirm-shaming, no gamification — ✅ all respected in v0.1.0.
