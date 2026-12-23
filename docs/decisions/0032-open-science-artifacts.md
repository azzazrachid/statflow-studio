# 0032 — Open-science artifacts: DOI, JOSS draft, StatFlow-Bench

**Status.** Accepted (2026-12-22), Phase 4.

## Context

The thesis should leave citable, reusable material (§15): a DOI for the software, a paper draft, and an
open benchmark that others can use to evaluate AI statistical assistants.

## Decision

- **CITATION.cff** stays the single citation source; GitHub renders it as "Cite this repository". The
  **DOI comes from Zenodo**, which archives each GitHub release once the repository is connected: only the
  repository owner can do that, so the steps are written in `docs/cite.md` and no DOI is invented.
- **JOSS draft** in `paper/paper.md` (+ `paper.bib`): summary, statement of need, comparison, evaluation,
  references. It is a draft to submit after the defence.
- **StatFlow-Bench** (`bench/statflow-bench/`) publishes the 50 evaluation scenarios with their datasets,
  expected plans and reference methods under **CC BY 4.0**, generated deterministically by
  `scripts/bench/build_statflow_bench.py` with a SHA-256 manifest.

## Consequences

The software, the paper and the dataset are separately citable, and the benchmark can be reused to
compare other tools. Publishing the dataset on Zenodo is a user action, like connecting the repository.
