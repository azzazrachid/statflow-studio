# Phase 3 — Delight, learning, polish (v0.4.0)

**Target:** June 2027 · **Started:** 2026-12-19

## Goal
StatFlow feels rewarding and teaches while you work — without dark patterns (§6.3). A first-time user gets
a meaningful result in under 90 s, understands it in their language, and leaves with something to share.

**Gate:** hallway test with 5 users — SUS ≥ 80, time to first value < 90 s; ethics checklist (§6.3) passed.

## Scope (in order of work)
| # | Area | Deliverables |
|---|---|---|
| 1 | Discoveries | `core/statflow_core/insights/`: scan pairs of variables (correlations, group differences, associations), Benjamini–Hochberg across *all* tests run, effect-size floor, at most 3 shown, labelled *exploratory*; each discovery can be added as a real node; panel in the UI |
| 2 | Session summary & celebration | Peak-end summary (steps done, key findings from executed nodes, step counts measured — no invented "time saved"), first-result celebration (off switch, reduced motion) |
| 3 | Templates | "Save as template" (personal templates in the user data dir) and a gallery of 8 built-in templates using existing nodes; templates needing post-thesis toolboxes (sales forecast, inventory optimisation) are listed as *coming later*, not faked |
| 4 | Academy | 20 five-minute missions on real datasets with checks on the *user's workflow* (badges earned by doing), mastery per concept, glossary en/fr/ar, Teach-me illustrations (SVG), optional learning-days counter (off by default) |
| 5 | Story Mode (lite) | context → question → key finding → evidence → implication → action, each sentence linked to its node and number; audience switch (teacher, manager, executive, public); HTML story export with removable "Made with StatFlow" footer |
| 6 | Dashboard Builder (lite) | KPI tiles + charts from executed nodes, misleading-chart warnings (truncated axis, dual axis, pie with many slices, 3-D, missing n) |
| 7 | i18n | analysis sentences (interpretation templates), parameter labels and help in French and Arabic; docs site fr/ar for the main pages |
| 8 | Polish | accessibility pass (axe-core in e2e, keyboard, contrast), Copy chart/table for Word/PowerPoint, report themes (APA, Corporate, Minimal), classic menu mode, performance pass (100k-row timings) |
| 9 | Distribution | auto-update from GitHub Releases (Tauri updater with signed update artifacts); code signing documented as unavailable unless a certificate is provided |

## Out of scope
Study Mode and telemetry (Phase 4), R worker, time series/OR toolboxes (Phase 5+).

## Decisions to record
0018 Discoveries (exploratory, FDR) · 0019 Academy mastery model · 0020 Story/Dashboard model and chart
warnings · 0021 Updater and signing
