# 0002 — Toolbox and manifest layout

**Context.** Nodes must be pluggable (§8.1, plugin exception) and the same mechanism must work in a source
checkout and in the PyInstaller-frozen sidecar.

**Decision.** Each node is a folder `toolboxes/<toolbox>/nodes/<node>/` with `node.yaml` (validated by
`core/statflow_core/nodes/schema/node.schema.json`) and an implementation file named by `entrypoint`,
exposing `run(inputs, params, ctx) -> dict`. The registry discovers built-in toolboxes plus folders listed
in `STATFLOW_PLUGIN_PATH`, and imports implementations by file path (`importlib.util`). A broken manifest
is skipped and reported (`/api/health → manifest_errors`), never fatal.

**Consequences.** Built-in nodes and plugins use exactly the same contract. Implementations may only import
modules that the frozen core bundles (pandas, numpy, … and `statflow_core`); plugin dependencies are a
Phase 5 topic (per-plugin virtual environments).
