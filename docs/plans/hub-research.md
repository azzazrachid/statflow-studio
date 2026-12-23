# StatFlow Hub and StatFlow Research

**Started:** 2026-12-22. Two briefs; built in slices so no existing feature is disturbed (the regression
baseline must stay green).

## Goal
- **StatFlow Hub**: discover, install, reuse and share ready-made workflows (an in-app marketplace inspired
  by ComfyUI Manager and Hugging Face Hub).
- **StatFlow Research**: one workspace for the whole research lifecycle (topic → literature → design →
  questionnaire → data → analysis → interpretation → document), AI-assisted but never fabricating.

## Principles
- Reuse what exists: the node registry and executor for compatibility checks, `.sflow` projects as the
  package format, the report renderer for documents, the guide providers for AI, the change-set protocol
  for anything the agent applies.
- Nothing leaves the computer unless the user acts: the Hub reads a local index by default; a remote
  index is fetched only when the user asks; AI is off by default.
- Modular: each slice has its own module, API and tests.

## Stages
### StatFlow Hub
| # | Slice | Content |
|---|---|---|
| H1 | Library and search | `core/statflow_core/hub/`: workflow metadata, bundled official index, search by method/category/keyword, details; install/uninstall into the user data dir with node compatibility checks (`/api/hub`) |
| H2 | Sidebar | collapsible Hub section in the left sidebar: search, categories, featured, installed, details and one-click install/open |
| H3 | Community | structured submission (a `SUBMITTING.md` + a package template + validation script for a public GitHub repository), badges official/verified/community |
| H4 | Remote index | fetch a community index over HTTPS only on request, with checksum verification |

### StatFlow Research
| # | Slice | Content |
|---|---|---|
| R1 | Project workspace | a research project file (title, problematique, objectives, hypotheses, variables, references, questionnaire, datasets, analyses, drafts) saved next to the project and resumable; `core/statflow_core/research/` |
| R2 | Research assistant | outlines, hypotheses, methodology suggestions through the existing guide providers, grounded in the project (never invented references) |
| R3 | Questionnaire designer | visual editor (multiple choice, Likert, rating, open, matrix, conditional logic), CSV export/import, AI question generation from objectives |
| R4 | Analysis integration | responses imported and profiled, method suggestions from the Advisor, analyses connected to the workflow, results written into the project |
| R5 | Document generation | thesis/article templates (APA, IEEE, Chicago), automatic tables of contents/figures/tables, references, Word/PDF export through the report renderer |
| R6 | Research agent and supervisor | the staged agent with approvals, and a supervisor mode that lists methodological weaknesses |

## Out of scope for now
A hosted web marketplace, ratings, accounts, and direct Google Forms / Microsoft Forms / Qualtrics
integration (they need OAuth apps and network access) - the architecture keeps a place for them
(a remote index, a submission repository, an integration interface).

## Decisions to record
0033 Hub package format and trust badges · 0034 Research project workspace and document pipeline.
