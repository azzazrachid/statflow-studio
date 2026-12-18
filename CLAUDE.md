# CLAUDE.md — StatFlow Studio

The master specification is `STATFLOW_MASTER_PROMPT_v2.md` (phases, rules, appendices). This file is the
working summary: architecture, commands, conventions, decisions. Keep it current.

## Current state
Phase 0 (v0.1.0) — walking skeleton. See `PROGRESS.md` and `docs/plans/phase-0.md`.

## Architecture
```
apps/web        React 18 + TS + Vite + React Flow (@xyflow/react 13) + Zustand + Tailwind 4 + i18next
apps/desktop    Tauri 2 shell (Rust). Starts the frozen Python core as a child process (src-tauri/src/sidecar.rs)
core/statflow_core   Python 3.12 package: FastAPI API, node contract, DAG executor, .sflow projects
toolboxes/<tb>/nodes/<node>/{node.yaml,impl.py}   node manifests + implementations (plugins use the same layout)
sample_data/    students.csv (Appendix B generator, unchanged, seed 2027)
tests/          unit/, reference/ (YAML cases vs R/textbook values)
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
| Installer | `pnpm --filter desktop tauri build` → `apps/desktop/src-tauri/target/release/bundle/{nsis,msi}` |
| Release assets | `uv run python scripts/release/post_release.py --tag vX.Y.Z [--publish]` |
| Licences | `uv run python scripts/release/third_party_licenses.py [--check]` |
| Docs | `uv run python scripts/docs/generate_node_reference.py && uv run mkdocs serve` |

Rust is in `%USERPROFILE%\.cargo\bin` (add to PATH in Git Bash: `export PATH="$HOME/.cargo/bin:$PATH"`).
Local Node is 20: keep Vitest 4 / jsdom 26 (Vitest 5 and jsdom 31 need Node 22). CI uses Node 22.
TypeScript is pinned to 6.0 (typescript-eslint supports < 6.1).

## Conventions
- Conventional Commits; small commits; push at end of session. Tag `vX.Y.Z` triggers `release.yml`.
- **Tests first** for statistics; every stats node gets a YAML reference case in `tests/reference/`.
- Nodes raise `NodeError(message, why=, fix=, code=)` — never bare exceptions for user mistakes.
- Interpretation text only from `interpretation_template` filled with real outputs (`ctx.interpret(...)`).
- Never hard-code paths; use `statflow_core.paths`. Test with spaces and Arabic/French characters.
- All UI strings in `apps/web/src/i18n/locales/{en,fr,ar}.json` (key parity is tested). Use logical CSS
  (`ms-/me-/ps-/pe-/start/end`) so RTL works.
- `scripts/sample_data/generate_students.py` must stay byte-identical to Appendix B (excluded from ruff).
- Never copy code from reference repos or proprietary software (§2.1). Never invent numbers (§2.3).
- Ask before system-level installs or downloads > 200 MB.

## Decisions (ADRs in docs/decisions/)
0001 package layout · 0002 toolbox/manifest layout · 0003 .sflow v1 JSON · 0004 sidecar protocol ·
0005 Vega-Lite charts with CSP-safe interpreter · 0006 no Arrow/Polars/DuckDB in Phase 0 · 0007 licence policy ·
0008 own release script instead of tauri-action uploads (exact asset names) · 0009 0.x releases are
"Preview"-labelled normal releases so releases/latest/download works
