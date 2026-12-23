# Phase 4 — Evaluation kit and thesis release (v1.0.0)

**Target:** end of April 2027 · **Started:** 2026-12-22

## Goal
StatFlow becomes evaluable and citable: a Study Mode that runs the thesis protocol end to end (tasks,
timers, questionnaires, anonymised export, the analysis project of the exported data), a local-only
telemetry log, the thesis screenshot set, and the open-science artifacts (Zenodo DOI, JOSS draft,
StatFlow-Bench). Nothing here changes how analyses compute; the regression baseline must stay green.

**Gate:** v1.0.0 released as "latest" with a signed (or documented unsigned) `.exe`; a pilot study with
2 participants runs end to end and produces the merged CSV and the analysis project.

## Stages
Pre-release versions `1.0.0-N` (core `1.0.0aN`), tag `v1.0.0-N`, as with the previous phases.

### Stage 1 — Study Mode engine (`core/statflow_core/study/`)
- Session model and consent record: informed consent text, anonymous participant code (generated, no
  name or e-mail anywhere), profile questions (age band, gender, field, statistics experience,
  English/French/Arabic comfort), condition (StatFlow / external tool), set (A / B).
- Tasks T1–T5 from the thesis protocol, Set A / Set B variants, each with its dataset, written brief,
  success criterion and the reference method: T1 group comparison, T2 association, T3 regression,
  T4 modification of an existing analysis, T5 reproduction of a shared project.
- Automatic measures from the executed workflow: task time (monotonic timer, pause-aware), interaction
  count, method used (node types), final result (values hash), modification success, identical re-run
  (workflow output hashes compared).
- Questionnaire texts and scoring: SUS (10 items, Brooke's score, Sauro & Lewis curved grading scale), raw
  NASA-TLX (6 scales, performance reversed, mean), perceived transparency (8 items), comprehension quiz
  (5 items per task example); texts en/fr/ar in `core/study/i18n/` (Appendix F).
- Export: one anonymised CSV per participant, a merged dataset, a data dictionary, and an event log
  (timestamp, task, action, seconds) with no free text from the user's data.
- Unit tests: scoring formulas against worked examples, anonymity (no personal field leaves), task
  success and identical re-run from real executor runs, merged CSV shape.

### Stage 2 — Study Mode API and interface
- `POST /api/study/...` session start/resume, task start/finish, questionnaire submit, export; sessions
  are saved under the user data dir so a crash does not lose them.
- Settings → "Research / Study Mode" (hidden unless enabled by a settings flag), consent screen, task
  runner with the timer window, questionnaire forms, export screen, and the "external tool" timer mode
  (jamovi or any tool) so both conditions are measured identically.
- The tasks open real sample/template projects; the counters read the workflow store (no separate mock).
- Web tests (Vitest) and Playwright e2e: consent → task → questionnaire → export with axe scans.

### Stage 3 — Study analysis project and pilot
- Generate a ready-made `.sflow` that analyses the merged dataset (paired t-test / Wilcoxon, Holm
  correction across instruments, effect sizes, descriptives) plus an R script, both from the real
  exported columns; the project opens in StatFlow and re-runs identically.
- A documented pilot protocol (`docs/study/`) and the end-to-end pilot with 2 participants.

### Stage 4 — Local telemetry (opt-in, privacy-first)
- Local event log of HEART metrics (task success, time to first value, feature usage, errors) in the
  user data dir; off by default, never sent anywhere, cleared from Settings, exportable by the user.
- `docs/privacy.md` updated with exactly what is logged and that nothing leaves the computer.

### Stage 5 — Screenshots and documentation
- Extend the existing Playwright docs-shots setup (`apps/web/docs-shots/`) to the §14.3 figure set
  (fig17–fig29), 1920×1080, en/fr/ar and light/dark where meaningful, into `docs/assets/screenshots/`.
- Docs complete in the three languages for the new features; every tutorial run before it is listed.

### Stage 6 — Open science
- `CITATION.cff` current; Zenodo connection instructions (each release gets a DOI) and a "Cite StatFlow"
  box; `paper/paper.md` in JOSS format (summary, statement of need, comparison, references).
- **StatFlow-Bench**: the 50 agent scenarios + reference analyses published as a separate open dataset
  (CC BY 4.0) with a README and a licence.

### Stage 7 — Release v1.0.0
- Regenerate every benchmark page from real runs; update `README`, `ROADMAP`, `PROGRESS`, `CLAUDE.md`,
  ADRs; final gate checklist (Appendix G) with the known user actions left explicit.

## Scope table (from the master prompt)
| # | Area | Deliverables |
|---|---|---|
| 1 | Study Mode (§14.1) | consent, participant code, tasks T1–T5 (A/B), automatic measures, SUS / NASA-TLX / transparency / quiz, CSV + merged export, analysis project + R script, external-tool timer |
| 2 | Local telemetry (§14.2) | local-only HEART event log, opt-in export, privacy docs |
| 3 | Screenshots (§14.3) | fig17–fig29 via Playwright, en/fr/ar, light/dark, 1920×1080 |
| 4 | Benchmarks and docs | all benchmark pages regenerated from real runs; docs in 3 languages; tutorials tested |
| 5 | Open science (§15) | `CITATION.cff`, Zenodo DOI, JOSS `paper.md` draft, StatFlow-Bench dataset |

## Out of scope
Any change to statistical results (new methods stay in Phase 5+); the actual SUS/hallway sessions with
people (a user action); connecting the repository to Zenodo (needs the account owner); code signing
without a certificate (documented unsigned, ADR 0022).

## Decisions to record
0030 Study Mode data model and anonymisation · 0031 local telemetry (opt-in, never sent) · 0032
open-science artifacts (Zenodo DOI, JOSS draft, StatFlow-Bench licence).
