# 0001 — Python package layout

**Context.** §8 shows `core/api`, `core/graph`, … directly under `core/` and names the package
`statflow_core`. A directory called `core` cannot be imported as `statflow_core` without build-tool tricks
that break editable installs and PyInstaller analysis.

**Decision.** The package lives in `core/statflow_core/` with the sub-packages of §8 (`api`, `graph`,
`nodes`, `data`, `project`, `reports`, later `advisor`, `guide`, `insights`, `academy`, `study`,
`telemetry`, `engines`). `pyproject.toml` at the repo root builds it with hatchling.

**Consequences.** Imports are `statflow_core.<module>` everywhere; one extra directory level compared to §8.
Sub-packages for later phases are created when they get code (no empty placeholders).
