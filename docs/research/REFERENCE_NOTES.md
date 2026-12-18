# Reference notes (architecture study)

The optional, time-boxed reference study of Phase 0 (§16) was **limited to public documentation**; no
repository was cloned into `./reference/` in Phase 0, and no code was read for re-use. These notes record
architectural *ideas* and how StatFlow addresses them with its own design. They will be extended if
repositories are studied in later phases (always notes only — §2.1).

| Project | Public-documentation observation | Consequence for StatFlow |
|---|---|---|
| Orange (orange3, orange-canvas-core) | Widgets communicate through typed signals; the canvas is a separate library from the widgets | Typed ports (`table`, `chart`, …) checked when connecting; the node contract is independent of the UI |
| KNIME | Nodes have explicit states and cache their outputs; workflows are portable files | State badges; content-hash cache; portable `.sflow` (ADR 0003) with location-independent hashes |
| jamovi | Analyses are defined declaratively (options and results described in YAML) and the UI is generated from them | `node.yaml` declares parameters, and the inspector form is generated from it (no per-node UI code) |
| JASP | Results are rendered from structured output with APA formatting | Nodes return structured tables; APA rendering is a separate concern (Phase 1 reports) |
| Tauri | Sidecar processes can be bundled with the app | Python core frozen with PyInstaller `--onedir` and supervised by the Rust shell (ADR 0004) |
