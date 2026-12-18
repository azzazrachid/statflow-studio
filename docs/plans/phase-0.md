# Phase 0 — Foundations, walking skeleton, GitHub, Windows installer (v0.1.0)

**Target:** end of January 2027 · **Started:** 2026-12-18

## Goal
A user downloads `StatFlow-Studio-Setup-x64.exe` from GitHub Releases, installs it without admin rights,
loads `students.csv`, and runs **Read CSV → Describe → Histogram** on a visual canvas with live previews.

## Scope (in)
| # | Deliverable | Done when |
|---|---|---|
| 1 | Environment: git, gh, uv + Python 3.12, Node 20 + pnpm, Rust stable, VS Build Tools | table in `PROGRESS.md` |
| 2 | Monorepo scaffold, licence files (AGPL-3.0 + plugin exception), `CLAUDE.md`, pre-commit | files committed |
| 3 | Node contract: `node.schema.json`, manifest loader, registry | every manifest validates in tests |
| 4 | 3 nodes: `io.read_csv`, `explore.describe`, `viz.histogram` | unit tests with hand-checked values |
| 5 | DAG executor with SHA-256 content-hash cache (§8.2) | cache-hit test, identical re-run test |
| 6 | FastAPI: `/health`, `/nodes`, `/workflow/run`, `/files/upload`, `/sample-data`, `/project/*` | API tests |
| 7 | React + React Flow UI: palette, canvas (drag, connect, run), inspector, preview | builds; Vitest green |
| 8 | Tauri 2 shell starting the PyInstaller `--onedir` core, NSIS per-user `.exe`, MSI, portable zip | local build installs & runs |
| 9 | GitHub repo, CI (Windows required), release workflow, Pages site | workflows green |
| 10 | Sample data (Appendix B unchanged), README (Appendix A), docs site, research notes | site live |

## Scope (out — later phases)
WebSocket progress (Phase 1), Excel/SPSS connectors (Phase 1), Method Advisor & AI (Phase 2),
command palette & home screen polish (Phase 2), full fr/ar + RTL (Phase 3), auto-update & signing (Phase 3),
Playwright e2e (Phase 2, when the ≤ 6-click path exists).

## Design decisions to record (ADRs)
- 0001 Python package layout (`core/statflow_core`)
- 0002 Node manifests live in `toolboxes/<toolbox>/nodes/<node>/` and are loaded by file path
- 0003 `.sflow` v1 is a JSON document
- 0004 Sidecar ↔ shell protocol (random port, per-launch token, stdin-EOF shutdown)
- 0005 Charts are Vega-Lite specs computed in Python (deterministic bins), rendered by vega-embed
- 0006 No PyArrow/Polars/DuckDB in Phase 0 to keep the installer small; added in Phase 1

## Gate
Download the `.exe` from the GitHub release, install without admin, load `students.csv` → Describe →
Histogram. Website live with a working Download button.
