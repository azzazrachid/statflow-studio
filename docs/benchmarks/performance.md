# Performance benchmark

Measured on 2026-12-19 with `scripts/metrics/performance.py` (StatFlow core 0.3.0, Python 3.12.13, pandas 3.1.2, NumPy 2.5.5) on Windows 11, Intel64 Family 6 Model 140 Stepping 1, GenuineIntel.
Each size runs in a fresh process through the engine's executor (no HTTP layer). The CSV is
generated with a fixed seed into a folder whose name has spaces, accents and Arabic, then deleted.
Times are wall-clock seconds from a single run; they vary with disk cache and background load.

| Step | 100 000 × 50 | 1 000 000 × 50 |
|---|---:|---:|
| CSV size on disk | 32.3 MB | 324.3 MB |
| Import CSV (cold, includes file fingerprint) | 0.17 s | 1.72 s |
| Preview sent to the UI (first 100 rows, JSON) | 0.031 s (43.0 KB) | 0.247 s (43.1 KB) |
| Describe (all 50 columns) | 0.27 s | 4.514 s |
| Data Quality Score | 0.22 s | 4.303 s |
| Independent t-test | 0.826 s | 1.708 s |
| Histogram | 0.017 s | 0.071 s |
| Correlation (5 columns) | 0.238 s | 2.507 s |
| Linear regression (3 predictors) | 1.184 s | 2.995 s |
| First run of the 6 analysis nodes (wall) | 2.8 s | 16.1 s |
| Whole response serialised (JSON) | 0.106 s (460.8 KB) | 0.67 s (491.9 KB) |
| Cached re-run, nothing changed | 0.062 s | 0.001 s |
| Change one t-test parameter | 0.033 s (1 node recomputed) | 0.254 s (1 node recomputed) |
| Peak memory of the process | 278 MB | 1142 MB |

## Changes from the first measurement (same day, same machine, 1 000 000 × 50)
- Data Quality Score 17.2 s → 4.3 s: duplicate rows found by hashing first, then compared
  exactly; text checks run once per distinct value; constant columns found without counting values.
- Regression report 6.2 MB → 0.3 MB (at 100 000 rows): the residual plot draws a random sample of
  5 000 points, like the scatter plot; the model still uses every row.
- Table preview 0.23 s → 0.03 s (at 100 000 rows): the level list for group pickers is skipped as
  soon as the first 1 000 rows already have too many distinct values.
- First run of the 6 analysis nodes: 28.8 s → 16.1 s.

## Not measured
- **Worker crash recovery**: the engine runs nodes in its own process and the desktop shell
  does not restart it after a crash yet, so there is nothing to time.
- Times inside the packaged app (frozen engine) and through the HTTP layer.

Raw results: `performance.json` next to this file.
