# Windows test matrix

Gate test for each release (§11.3): install on a clean machine **without Python or R**, open sample data,
run the workflow. Results are recorded only after the test was actually performed.

| Release | Machine | Install type | Admin rights | Steps | Result | Date |
|---|---|---|---|---|---|---|
| v0.1.0 | Developer PC, Windows 11 Pro (build 26300), has Python | NSIS installer, per-user | not required | Install → Try with sample data → Describe → Histogram | see PROGRESS.md | 2026-12-18 |
| v0.1.0 | Clean Windows 10 / 11 VM or Windows Sandbox | NSIS installer | — | same | **pending** | — |

Windows Sandbox (Windows Pro/Enterprise) is the quickest clean machine: enable it in
*Turn Windows features on or off*, copy the installer inside, run it.
