<p align="center"><img src="docs/assets/logo.svg" width="96" alt="StatFlow Studio logo"></p>
<h1 align="center">StatFlow Studio</h1>
<p align="center"><b>Ask a question. See the workflow. Trust the answer.</b><br>
Free, open-source, AI-guided visual data analysis — from raw data to a report in minutes.</p>
<p align="center">
  <a href="https://github.com/azzazrachid/statflow-studio/releases/latest/download/StatFlow-Studio-Setup-x64.exe"><b>⬇ Download for Windows</b></a> ·
  <a href="https://azzazrachid.github.io/statflow-studio/">Documentation</a> ·
  <a href="https://azzazrachid.github.io/statflow-studio/getting-started/quick-start/">5-minute quick start</a> ·
  <a href="https://github.com/azzazrachid/statflow-studio/discussions">Community</a>
</p>
<p align="center">
  <a href="https://github.com/azzazrachid/statflow-studio/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/azzazrachid/statflow-studio/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/azzazrachid/statflow-studio/releases"><img alt="Release" src="https://img.shields.io/github/v/release/azzazrachid/statflow-studio?include_prereleases&label=release"></a>
  <a href="LICENSE"><img alt="Licence: AGPL-3.0 with plugin exception" src="https://img.shields.io/badge/licence-AGPL--3.0%20%2B%20plugin%20exception-blue"></a>
  <a href="https://azzazrachid.github.io/statflow-studio/"><img alt="Docs" src="https://img.shields.io/badge/docs-online-informational"></a>
</p>

> **Status: v1.0.0 (Phase 4 of 4, thesis release).** Data import, preparation, classical, survey and
> multivariate statistics validated against R, the Flow Guide and assistant (works offline; optional local
> or hosted AI), Word/HTML/PDF reports, R/Python/Quarto export, Discoveries, Academy, Story Mode and
> dashboards, and a Study Mode for usability evaluation, fully in English, French and Arabic. The
> independent usability study is still to be run; see the [roadmap](ROADMAP.md).
> Everything listed under "Planned" is not available yet.

## Why StatFlow?
- **Guided** — a 7-step journey and a Method Advisor tell you which analysis fits your question and check its assumptions.
- **Trustworthy** — every number comes from tested statistical code, validated against reference results; the AI never invents a statistic.
- **Transparent & reproducible** — every step is a visible node; results are cached by content hash, so re-opening a project gives identical results.
- **Simple** — drop a file, see a result immediately; interface in English, French and Arabic (right-to-left).
- **Private** — works fully offline; no account, no telemetry. AI is optional and off by default (local model or your own key).

## Quick start (Windows)
1. Download the installer above and run it (no admin rights needed).
   *If Windows SmartScreen appears, click "More info" → "Run anyway" (see [why](docs/download.md)).*
2. Click **Try with sample data**.
3. Click the **Describe** node to read the summary, then add a **Histogram** from *Suggested next*.

Locked-down PC? Use the **portable zip** from the [releases page](https://github.com/azzazrachid/statflow-studio/releases).

## Features
| | Status |
|---|---|
| Visual workflow canvas (drag, connect, live re-run, undo/redo) | ✅ v0.1 |
| Read CSV (auto separator, decimal comma, UTF-8 / Windows-1252 / Windows-1256 detection) | ✅ v0.1 |
| Describe (n, missing, mean, SD, SE, quartiles, skewness, kurtosis) and Histogram | ✅ v0.1 |
| Results "in words" generated only from computed values | ✅ v0.1 |
| Open `.sflow` project format with reproducible content hashes | ✅ v0.1 |
| Open Excel, SPSS (with labels), Stata, Parquet and SQLite files | ✅ v0.2 |
| Data dictionary · Data Quality Score with one-click, visible fixes | ✅ v0.2 |
| 14 preparation nodes (filter, recode, compute with safe formulas, join, reshape, missing values…) | ✅ v0.2 |
| Classical statistics: t-tests, ANOVA + post hoc, χ² / Fisher, correlations, non-parametric tests, linear & logistic regression, power | ✅ v0.2 — validated against R ([10/10 Appendix C](docs/benchmarks/reference_validation.md)) |
| Three-layer results · traffic-light assumption checks · APA tables · Copy for Word | ✅ v0.2 |
| Bar chart, Box plot, Scatter plot, Histogram (colour-blind-safe) | ✅ v0.2 |
| English / French / Arabic (RTL) interface, node help and result sentences | ✅ v0.4 *(report headings and table labels still English)* |
| Flow Guide — ask in your own words → editable plan → approve → answer (AI off, Ollama or Claude key) | ✅ v0.3 *(Preview)* |
| Method Advisor with traffic lights · Pitfall guardian (causal wording, multiple tests…) | ✅ v0.3 |
| Survey toolbox: LimeSurvey/Kobo import, reverse items, scale scores, α / ω, factor analysis | ✅ v0.3 — validated against R `psych` |
| Reports (Word / PDF / HTML, methods section, APA tables, Arabic RTL) · APA / Corporate / Minimal themes | ✅ v0.3 · themes v0.4 |
| Code export (Python, R, Quarto) reproducing the numbers | ✅ v0.3 |
| Guided journey bar · templates · command palette (Ctrl+K) · time-travel history | ✅ v0.3 |
| Academy — 20 missions checked on your real workflow | ✅ v0.4 |
| Discoveries (exploratory, false-discovery-rate controlled) · session summary · template gallery | ✅ v0.4 |
| Story Mode and Dashboard Builder with misleading-chart warnings | ✅ v0.4 *(Preview)* |
| Copy charts as images and tables for Word/PowerPoint/Excel · classic menus (Data, Analyse…) | ✅ v0.4 |
| Signed updates from GitHub Releases (you choose when) · WCAG 2.1 AA checks · [performance](docs/benchmarks/performance.md) | ✅ v0.4 |
| Parameter validation · column checks before running · "See the code" inspector with tested Python/R equivalence | ✅ v0.5 |
| Assistant dock: @node references, typed commands, diff cards for every AI edit (one undo), assumption checks | ✅ v0.5 *(Preview)* |
| Logistic Predict mode (cross-validation, ROC with DeLong confidence interval) | ✅ v0.5 |
| Multi-agent Method Advisor (the rules engine keeps the final word) | ✅ v0.6 *(Preview, opt-in)* |
| Code workspace: Python and R consoles, save code as a node | ✅ v0.6 |
| PCA, k-means, decision tree, survival (Kaplan–Meier, log-rank, Cox), equivalence test (TOST), multiverse analysis | ✅ v1.0 |
| Study Mode (SUS, NASA-TLX, tasks T1–T5, anonymous CSV export) · local opt-in usage log, never sent | ✅ v1.0 |
| StatFlow Hub (official workflows) · StatFlow Research projects · reproducibility certificate · edit data in a spreadsheet | ✅ v1.0 |

## How StatFlow compares
A factual comparison will be published with v1.0 once the features exist. The ideas we borrow (never the
code) are documented in [docs/research/INSPIRATION.md](docs/research/INSPIRATION.md).

## Documentation · Examples · Roadmap · Contributing · Citation · Licence
- [Documentation](https://azzazrachid.github.io/statflow-studio/) · [Roadmap](ROADMAP.md) ·
  [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) ·
  [Security](SECURITY.md) · [Support](SUPPORT.md)
- **Cite StatFlow:** see [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button) or
  [docs/cite.md](docs/cite.md); a Zenodo DOI is added to the v1.0.0 release.
- **Licence:** [AGPL-3.0-or-later](LICENSE) with a [plugin exception](PLUGIN_EXCEPTION.md) — plugins that use
  only the public node API may use any licence. Third-party components: [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

## Build from source
See [CLAUDE.md](CLAUDE.md#commands-windows-from-repo-root) and [docs/developer/setup.md](docs/developer/setup.md).

## Acknowledgements
Developed as part of a Master's thesis at the Higher School of Management and Digital Economy (ESGEN, Algeria).
