# Progress

## Phase 0 — Foundations, walking skeleton, GitHub, Windows installer (v0.1.0)
Started and completed 2026-12-18 (target: end of January 2027). Plan: `docs/plans/phase-0.md`.

### Environment (developer PC: Windows 11 Pro build 26300)
| Tool | Version | Notes |
|---|---|---|
| git / gh | 2.54 / 2.102 | gh logged in as `azzazrachid` |
| uv / Python | 0.11.24 / 3.12.13 | Python 3.12 installed by uv (system has 3.11) |
| Node / pnpm | 20.20.2 / 10.34.4 | CI uses Node 22 |
| Rust | 1.100.1 (MSVC) | installed with rustup (user profile) during Phase 0 |
| VS Build Tools | 2026 | C++ workload present |
| WebView2 | 159 | |
| NSIS / WiX | downloaded by Tauri | |
| R / Quarto / Ollama | not installed | not needed before Phase 1–2 |

### Deliverables
| # | Deliverable | Status |
|---|---|---|
| 1 | Environment check and installs | ✅ |
| 2 | Monorepo, AGPL-3.0 + plugin exception, NOTICE, third-party licences, CLAUDE.md, pre-commit | ✅ |
| 3 | Node contract (JSON Schema) + registry (plugin path, broken manifests skipped) | ✅ |
| 4 | Nodes: Read CSV, Describe, Histogram | ✅ |
| 5 | DAG executor with SHA-256 content-hash cache, location-independent | ✅ |
| 6 | FastAPI API with per-launch token | ✅ |
| 7 | React Flow UI: palette, canvas, inspector, previews, undo/redo, en/fr/ar (RTL), light/dark | ✅ |
| 8 | Tauri 2 shell + PyInstaller sidecar + NSIS per-user `.exe` + MSI + portable zip | ✅ |
| 9 | GitHub repo, CI, release workflow, Pages, CodeQL, Dependabot, labels, security settings | ✅ |
| 10 | Sample data (Appendix B, unchanged), README (Appendix A), docs site, research docs, ADRs 0001–0008 | ✅ |

### Measured results (all from real runs on the developer PC)
| Metric | Result | Target |
|---|---|---|
| Python tests | 46 passed; core + toolboxes coverage 91 % | coverage ≥ 80 % |
| Web tests (Vitest) | 14 passed | — |
| Reference validation (Describe vs R, `mtcars$mpg`) | 9 / 9 values pass | 100 % |
| Runtime dependency licences | 27 Python + 120 npm packages, 0 problems | 0 |
| Frozen core (PyInstaller onedir) | 86 MB uncompressed; ready line 1.5 s after spawn (warm) | — |
| NSIS installer / MSI | 30.2 MiB / 39.4 MiB | < 200 MB |
| Install | per-user, no admin rights, silent install exit code 0 | no admin |
| Engine listening after app launch | local build: 6.5 s first launch, ≈ 4.6 s warm; **released CI build: 2.9 s** | < 5 s cold start |
| Engine lifecycle | exits when the window closes **and** when the shell is force-killed | no orphan process |
| Engine exposure | bound to 127.0.0.1; `/api/health` without token → HTTP 401 | — |
| UI smoke test (headless Edge, dev build) | sample data → Describe "in words" visible ≈ 1.6–2.5 s after page load; Histogram, undo and Arabic RTL work; 0 page errors | time to first value < 90 s |

### Release verification (v0.1.0, built by GitHub Actions)
- Downloaded through the stable link `releases/latest/download/StatFlow-Studio-Setup-x64.exe` → SHA-256 matches
  `SHA256SUMS.txt`; silent per-user install exit code 0; window opens; engine on 127.0.0.1 answers 401
  without token; user data in `%LOCALAPPDATA%\org.statflow.studio`; engine exits when the window closes.
- Assets: setup.exe 30 MB, stable-name copy, MSI 39 MB, portable zip 37 MB, SHA256SUMS.txt.
- Website live with a working Download button.

### Deviations from the specification
- **Pre-release flag** (§11.4): GitHub's `releases/latest` ignores pre-releases, which broke the stable
  download link. 0.x builds are published as normal releases labelled "(Preview)" — ADR 0009.
- **CI on macOS**: the macOS *Python* job could not get a runner twice ("not acquired by Runner … capacity
  constraints"); the macOS *Web* job passed. Branch protection requires Windows + Linux checks.

### Issues found and fixed during Phase 0
- cp1252 decoded Arabic (cp1256) files without error → plausibility-scored encoding detection.
- Stale cache when a file was rewritten with the same size within the timestamp resolution → files
  modified in the last 2 s are always re-hashed.
- Install folder and user-data folder were the same (`%LOCALAPPDATA%\StatFlow Studio`) → user data moved
  to `%LOCALAPPDATA%\org.statflow.studio` so uninstall cannot delete uploads.
- *Suggested next → Histogram* from Describe plotted the summary table → summary nodes forward the
  connection to their data source.

### Not done / open (carried forward)
- **Gate test on a clean Windows 10/11 machine (VM or Windows Sandbox) without Python/R** — pending; only
  the developer PC was tested. See `docs/testing/windows-matrix.md`.
- **Cold start**: the very first launch of the local build took 6.5 s (> 5 s target; antivirus scanning
  of a new exe likely); the released build reached the engine in 2.9 s. Phase 1: lazy imports in the core.
- Code signing (SignPath application) and auto-update → Phase 3.
- 5-user hallway test → from Phase 2 (per Appendix G).
- Playwright e2e in CI (≤ 6-click path) → Phase 2; a local headless-Edge smoke test was run instead.
- Node help texts and "in words" summaries are English-only (UI chrome is translated) → Phase 3.
- Node handles are 14 px (Fitts rule asks for a ≥ 24 px hit area) → Phase 2 accessibility pass.

### Phase-gate checklist (Appendix G)
- [x] CI green on Windows (required) and Linux; macOS Web green, macOS Python blocked by GitHub runner capacity
- [x] Reference tests 100 % · coverage ≥ 80 % for core
- [x] Windows `.exe` + portable zip + SHA256SUMS attached to the GitHub pre-release; stable link
- [ ] Installed and tested on a clean Windows machine without Python/R (**pending — user action**)
- [x] Docs site updated (en)
- [x] README features/roadmap updated with real status only
- [x] Simplicity contract (§5) and ethics checklist (§6.3) reviewed (see below)
- [ ] 5-user hallway test notes (from Phase 2)
- [x] `PROGRESS.md`, `CHANGELOG.md`, `CLAUDE.md`, ADRs updated; tag pushed

**§5 simplicity contract, Phase 0 status:** 1 one-screen start ✅ · 2 drag & drop CSV ✅ (other formats P1;
Data Quality Score P1) · 3 ask in own words 🔜 P2 · 4 plain language 🟡 (help texts; glossary tooltips P2) ·
5 smart defaults ✅ · 6 undo ✅ (graph and parameters; time-travel history P2) · 7 never a dead end ✅
(empty states and errors with fix) · 8 keyboard 🟡 (Space, Ctrl+Z/Y/S/O, Delete, ?; Ctrl+K and `/` P2) ·
9 no installation pain ✅ (per-user exe, offline; unsigned) · 10 five-second rule — to be verified in
hallway tests.

**§6.3 ethics:** no guilt/loss messages, no urgency, no notifications, no feeds, no telemetry, no sign-up,
open `.sflow` format, no confirm-shaming, no gamification — ✅ all respected in v0.1.0.
