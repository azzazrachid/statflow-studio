# 0006 — No PyArrow / Polars / DuckDB in Phase 0

**Context.** §8.2–8.3 plan Arrow, DuckDB and Polars. The Phase 0 nodes (Read CSV, Describe, Histogram)
need only pandas and NumPy, and the installer target is < 200 MB.

**Decision.** Phase 0 ships pandas + NumPy only (frozen core ≈ 86 MB uncompressed). PyArrow, DuckDB and
Polars are added in Phase 1 together with Parquet/SQL connectors and the 1M-row performance tests, with a
size check of the installer.

**Consequences.** Previews are produced from pandas; the API returns JSON previews. The Arrow IPC transport
between engines (§8.2) arrives with the R worker.
