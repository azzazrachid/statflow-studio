# Contributing to StatFlow Studio

Thank you for helping! StatFlow is built for students and analysts, so clarity and correctness matter more
than cleverness.

## Ways to contribute
- **Report a bug** or **suggest a feature** with the issue templates.
- **Translate** (French, Arabic, more): edit `apps/web/src/i18n/locales/*.json` — the test suite checks that
  every language has the same keys and placeholders.
- **Write a node**: see [docs/developer/node-contract.md](docs/developer/node-contract.md).
- **Improve docs**: everything under `docs/` is a Markdown page of the website.

## Development setup (Windows first)
Requirements: Git, [uv](https://docs.astral.sh/uv/), Node 20+ with pnpm, Rust stable (MSVC) and
Visual Studio Build Tools (C++) for the desktop app.
```
uv sync
pnpm install
uv run statflow-core --port 8765     # terminal 1: engine
pnpm dev                             # terminal 2: UI at http://localhost:5173
pnpm tauri dev                       # or: the desktop app
```

## Rules
1. **Tests first for statistics.** Every statistical result must be checked against a published or
   R-computed reference value stored in `tests/reference/` (YAML, with its source).
2. **Never copy code** from other projects' repositories or from proprietary software. Read documentation,
   papers and textbooks; then write your own implementation. Dependencies are fine if their licence passes
   `scripts/release/third_party_licenses.py --check`.
3. **Plain-language errors.** Raise `NodeError(message, why=..., fix=...)` for anything a user can fix.
4. **No invented numbers** in code, docs, README or release notes.
5. **All UI text in i18n files**; use logical CSS (`ms-`, `pe-`, `start`, `end`) so right-to-left works.
6. **Conventional Commits** (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, `ci:`), small PRs.

## Before opening a pull request
```
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
pnpm --filter web lint && pnpm --filter web test
```
CI must be green on Windows (required), Linux and macOS.

By contributing you agree that your contribution is licensed under AGPL-3.0-or-later with the StatFlow
plugin exception.
