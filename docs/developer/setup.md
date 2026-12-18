# Development setup (Windows)

**What you will achieve:** run StatFlow from source. **Time needed:** 20 minutes (plus downloads).

1. Install: [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/) (`winget install astral-sh.uv`),
   Node.js 20+ (`winget install OpenJS.NodeJS.LTS`) and pnpm (`npm i -g pnpm`), Rust
   (`winget install Rustlang.Rustup`) and Visual Studio Build Tools with "Desktop development with C++".
2. Clone and install:
   ```
   git clone https://github.com/azzazrachid/statflow-studio
   cd statflow-studio
   uv sync          # creates .venv with Python 3.12 (downloaded by uv if needed)
   pnpm install
   ```
3. Run:
   ```
   uv run statflow-core --port 8765    # engine
   pnpm dev                            # UI in the browser: http://localhost:5173
   pnpm tauri dev                      # desktop app (uses .venv Python in debug builds)
   ```
4. Test: `uv run pytest -q`, `pnpm --filter web test`.
5. Build the installer: `uv run python scripts/release/build_sidecar.py` then
   `pnpm --filter desktop tauri build`.

Paths with spaces and non-ASCII characters (e.g. `C:\Users\محمد\`) are supported and tested.
