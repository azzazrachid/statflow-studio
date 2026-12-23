# 0031 — Local telemetry (opt-in, never sent)

**Status.** Accepted (2026-12-22), Phase 4.

## Context

The thesis needs HEART-style usage evidence (task success, time to first value, feature usage, errors),
but §6.3 forbids hidden telemetry: no data may leave the user's computer without their decision.

## Decision

- The usage log is **off by default** and lives in `<user data>/telemetry` (settings + `events.jsonl`).
- Events are **sanitised at the engine**: an event name matching `[a-z][a-z0-9_.-]{0,40}` and flat values
  only (numbers, booleans, short strings). No data values, file names, column names or question texts are
  ever recorded - the interface sends only counts and durations.
- The user can read the summary (features, runs, errors, median time to first value), export it (JSONL or
  CSV) or clear it, in Settings. There is no upload endpoint: the API only writes locally.
- The log rotates at 5 MB, keeping the last 5 000 events.

## Consequences

The study can report adoption, task success and time to first value from real sessions. Nothing is sent
automatically; the researcher collects an export only from participants who agreed. `docs/privacy.md`
states exactly what is logged in the three languages.
