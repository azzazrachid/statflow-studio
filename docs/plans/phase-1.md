# Phase 1 — Data and classical statistics core (v0.2.0)

**Target:** end of February 2027 · **Started:** 2026-12-18

## Goal
From any common data file to a correct, explained classical analysis: import (CSV, Excel, SPSS with labels,
Stata, Parquet, SQLite) → data dictionary and Data Quality Score with one-click visible fixes → preparation →
descriptive and inferential statistics with three-layer results, APA tables and "Copy for Word".
**Gate:** the ten thesis reference analyses (Appendix C) match R exactly (10/10); Windows exe v0.2.0.

## Scope
| Area | Deliverables |
|---|---|
| Connectors | `io.read_excel`, `io.read_spss` (variable + value labels, measurement levels), `io.read_stata`, `io.read_parquet`, `io.read_sqlite`; "Open data" picks the reader from the file extension |
| Data understanding | `explore.data_dictionary` (labels, type, measurement level, missing, unique, value labels), `explore.data_quality` (0–100 score, issues, suggested fix nodes) |
| Preparation | filter, select/rename, recode, compute (safe expression language), join, pivot (long→wide), reshape (wide→long), missing values, outliers, dates, remove duplicates, clean text, convert types |
| Statistics (Python engine) | frequencies, cross-tabs, one-sample / Welch / Student / paired t-tests, one-way ANOVA + Tukey HSD, Welch ANOVA + Games–Howell, χ² + Cramér's V, Fisher exact (2×2), Pearson/Spearman/Kendall correlations, Mann–Whitney, Wilcoxon signed-rank, Kruskal–Wallis + Dunn, linear regression (+ VIF, residual checks, Cook's distance), logistic regression (odds ratios, AIC, pseudo-R², classification), power analysis |
| Assumptions | Shapiro–Wilk, Brown–Forsythe/Levene, expected-count rule, multicollinearity — shown as traffic lights in each result |
| Charts | bar chart, box plot, scatter plot (with fitted line) |
| Results | `report_block` port: one-sentence answer · plain explanation with effect sizes · technical APA output; explanation-level control; APA tables; "Copy for Word"; CSV download of tables |
| Validation | Appendix C suite (10 cases) + ≥ 1 reference case per statistical node (R outputs or documented hand calculations); generated `docs/benchmarks/reference_validation.md` |
| Carried from Phase 0 | faster cold start (lazy imports), Fitts-compliant handle hit areas |

## Out of scope (later)
Method Advisor and Pitfall guardian (P2), AI guide (P2), Word/PDF reports and code export (P2), survey
scales/EFA (P2), DuckDB/Polars and 1M-row performance suite (P2 perf pass), WebSocket progress (P2), R worker.

## Decisions to record
- 0010 Statistical results contract (`report_block`, flat `values` for grounding and reference tests)
- 0011 Safe expression language for Compute/Filter (AST whitelist, no `eval`)
- 0012 New runtime dependencies: SciPy, statsmodels, openpyxl, pyreadstat, PyArrow (installer size check)
- 0013 Data quality score formula
