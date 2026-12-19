# Usability gate — "Analyse my questionnaire" (Phase 2)

**Goal:** a non-expert goes from a raw questionnaire export to a Word report in **under 15 minutes**,
using only the Flow Guide (no manual node editing, no help from the facilitator).

## Status

| Check | How | Result |
|---|---|---|
| Automated path (same steps, scripted) | `pnpm --filter web e2e` → test *usability gate path* | Passes in CI: 6 clicks; 11.6 s on the development laptop (2026-12-19) |
| Session with a real non-expert | This protocol | **Not run yet.** Record each session below. |

The automated test shows that the path exists and works from a raw file. It does **not** replace a
session with a person: reading time, hesitation and understanding can only be measured with users.

## Participants

- 3–5 people with no statistics training beyond an introductory course (e.g. students in humanities,
  administrative staff). Not developers of StatFlow.
- Consent: the session is observed and timed; no personal data is recorded besides the profile chosen.

## Setup (facilitator)

1. Fresh install of the release build (or clear local storage: `statflow.*` keys), AI provider **off**.
2. Copy `sample_data/survey.csv` to the desktop as `enquête étudiants.csv`.
3. Start a stopwatch when the participant first touches the app; stop when the `.docx` file is saved.
4. Do not answer questions about the app. If the participant is stuck for more than 2 minutes, note it
   as a *blocker* and give the minimum hint; the session then counts as a failure for the gate.

## Task (read to the participant)

> "This file contains the answers to a student satisfaction questionnaire. Using StatFlow Studio and its
> Flow Guide, find out whether the questionnaire's scales are reliable and save a Word report you could
> send to your supervisor."

## What to record

| Participant | Profile chosen | Time to report (mm:ss) | Clicks | Blockers / hints | Could explain the result? (α in own words) | Notes |
|---|---|---|---|---|---|---|
| P1 | | | | | | |
| P2 | | | | | | |
| P3 | | | | | | |

**Pass:** every participant reaches the saved report in < 15:00 without a hint, and at least 2 of 3 can say
in their own words what the reliability result means.

## Expected path (for the facilitator only)

Open my data → choose the file → Flow Guide → "Analyse my questionnaire" → Propose a plan → read the
plan card (scales `sat`, `wl`; `sat3` reversed) → Approve and run → read the answer → Share → Create report.
