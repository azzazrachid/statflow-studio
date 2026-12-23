# Performance benchmark

Measured on 2026-12-22 with `scripts/metrics/performance.py` (StatFlow core 1.0.0, Python 3.12.13, pandas 3.1.2, NumPy 2.5.5) on Windows 11, Intel64 Family 6 Model 140 Stepping 1, GenuineIntel.
Each size runs in a fresh process through the engine's executor (no HTTP layer). The CSV is
generated with a fixed seed into a folder whose name has spaces, accents and Arabic, then deleted.
Times are wall-clock seconds from a single run; they vary with disk cache and background load.

| Step | 100 000 × 50 | 1 000 000 × 50 |
|---|---:|---:|
| CSV size on disk | 32.3 MB | 324.3 MB |
| Import CSV (cold, includes file fingerprint) | 0.32 s | 1.92 s |
| Preview sent to the UI (first 100 rows, JSON) | 0.079 s (43.2 KB) | 0.403 s (43.2 KB) |
| Describe (all 50 columns) | 0.486 s | 4.327 s |
| Data Quality Score | 0.501 s | 3.753 s |
| Independent t-test | 0.066 s | 0.183 s |
| Histogram | 0.012 s | 0.054 s |
| Correlation (5 columns) | 0.279 s | 1.815 s |
| Linear regression (3 predictors) | 1.074 s | 2.726 s |
| First run of the 6 analysis nodes (wall) | 3.79 s | 14.72 s |
| Whole response serialised (JSON) | 0.188 s (461.1 KB) | 0.511 s (492.1 KB) |
| Cached re-run, nothing changed | 0.005 s | 0.028 s |
| Change one t-test parameter | 0.045 s (1 node recomputed) | 0.274 s (1 node recomputed) |
| Peak memory of the process | 279 MB | 1190 MB |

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
