# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] — 2026-12-18 — Phase 0 "walking skeleton" (preview)

### Added
- **Visual workflow canvas**: add nodes by click (auto-connected to the selected node) or drag & drop,
  connect compatible ports, delete, undo/redo (`Ctrl+Z` / `Ctrl+Y`), live re-run after every change.
- **Home screen** with *Open my data*, *Try with sample data* and *Start from a template* (coming later);
  drop a CSV anywhere on the window.
- **Nodes**: *Read CSV* (automatic separator, decimal comma, UTF-8 / Windows-1252 / Windows-1256
  detection), *Describe* (n, missing, mean, SD, SE, min, quartiles, median, max, skewness G1, kurtosis G2),
  *Histogram* (automatic or fixed number of bars, Vega-Lite chart with Okabe–Ito colours).
- **Results "in words"** generated only from computed values; plain-language errors with *why* and *how to fix*.
- **Inspector** with beginner/advanced settings, help texts and *Suggested next* (max 3).
- **Projects**: open `.sflow` format (JSON) with software versions and content hashes of every result.
- **Engine**: node contract (JSON Schema), plugin-ready registry, DAG executor with SHA-256 content-hash
  cache (location-independent), FastAPI API with per-launch token.
- **Interface languages**: English, French, Arabic (right-to-left); light and dark themes.
- **Windows installer** (per-user NSIS, no admin rights; English/French/Arabic installer languages;
  `.sflow` file association), MSI and portable zip, SHA-256 checksums.
- **Reference validation** of *Describe* against R (`mtcars$mpg`): 9/9 values pass.
- Documentation website, sample dataset `students.csv` (Appendix B generator, seed 2027), CI on Windows,
  Linux and macOS, licence policy check, secret scan, CodeQL.

### Fixed before release
- Stale cache when a file was rewritten with the same size within the timestamp resolution.
- User data no longer stored in the installation folder (uninstall cannot delete uploads).
- *Suggested next* from Describe now connects to the data, not to the summary table.

### Known limitations
- Node help texts and "in words" summaries are in English only (translations in Phase 3).
- The installer is not code-signed yet (SmartScreen warning; see the download page).
- Only CSV import; no statistical tests yet (Phase 1).
