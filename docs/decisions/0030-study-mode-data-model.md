# 0030 — Study Mode data model and anonymisation

**Status.** Accepted (2026-12-22), Phase 4.

## Context

The thesis evaluates StatFlow against jamovi with tasks, timers and questionnaires (§14.1, Appendix F).
The data are personal: they must be anonymous, minimised, kept on the participant's computer and
exportable for analysis.

## Decision

- **Anonymous by construction.** The participant is identified by a generated code (`P-XXXXXX`, an
  alphabet without 0/O and 1/I). No name, e-mail or IP is stored. The profile holds broad bands only (age
  band, gender, field, experience, languages).
- **One session per (participant, condition)** (JSON under `<user data>/study`), because the design is
  within-participant: the paired analysis the thesis needs compares the two tools for the same person. The
  second condition reuses the profile and consent.
- **Structured answers only.** SUS, NASA-TLX, transparency and the quiz score are numbers; the quiz
  *answers* (free text) stay in the local session file and are never exported. The CSV export has one row
  per participant and condition plus a merged dataset and a data dictionary.
- **The analysis of the study is itself a StatFlow project**, generated from the exported columns
  (pivot by condition, paired t-test and Wilcoxon per outcome, Holm correction), with its R script produced
  by the code generator. Nothing about the analysis is hand-written.

## Consequences

The researcher reads the CSVs and the generated project; the raw JSON stays with the participant. A
missed condition is resumed by code. The task texts and the instruments live in `i18n/` (en/fr/ar) and the
protocol is documented in `docs/study/protocol.md`.
