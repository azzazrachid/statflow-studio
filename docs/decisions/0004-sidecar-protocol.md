# 0004 — Sidecar protocol between the Tauri shell and the Python core

**Context.** The UI runs in a webview; statistics run in a frozen Python process. The process must start
fast, never conflict on ports, never be reachable by other local web pages, and never outlive the app.

**Decision.**
- The shell starts `core/statflow-core.exe --port 0 --exit-on-stdin-eof` (Windows: `CREATE_NO_WINDOW`).
- The core binds `127.0.0.1` on a free port and prints `STATFLOW_READY port=<n>` on stdout.
- The shell generates a random token per launch (`STATFLOW_TOKEN`); the core rejects `/api/*` requests
  without the `X-StatFlow-Token` header. The UI obtains `{port, token}` through the Tauri command
  `backend_info`, which waits up to 90 s for the ready line.
- The core exits when its stdin reaches EOF, which happens when the shell exits *or crashes*; on normal
  exit the shell also kills the process after 1 s.
- stderr goes to `%LOCALAPPDATA%\org.statflow.studio\logs\core.log`.
- In debug builds the shell falls back to `.venv` Python (`python -m statflow_core`) for development.

**Consequences.** Works identically for the installer and the portable zip (core folder next to the exe).
CORS allows only Tauri origins and the Vite dev server.
