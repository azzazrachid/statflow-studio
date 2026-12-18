# 0012 — Phase 1 dependencies and installer size

**Context.** Phase 1 adds file connectors and classical statistics. ADR 0006 deferred PyArrow.

**Decision.** Add SciPy, statsmodels, openpyxl, pyreadstat and pyarrow (all BSD/MIT/Apache — ADR 0007).
Polars and DuckDB stay out until the 1M-row work needs them.

- Node implementations are loaded from `toolboxes/` at run time, and pandas imports file engines lazily,
  so `build_sidecar.py` lists them as hidden imports, and its smoke test now runs the statistics nodes and
  reads the sample data back from Excel, SPSS, Stata, Parquet and SQLite with the **frozen** engine.
- `pydoc` and `unittest` can no longer be excluded (pyarrow and SciPy import them).
- In the frozen Windows build, SciPy's BLAS extension deadlocks when its DLL is first loaded from a worker
  thread (found with `STATFLOW_HANG_DUMP` stack dumps; `OPENBLAS_NUM_THREADS=1` does not help).
  `sidecar_entry.py` imports `scipy.linalg` on the main thread before serving (≈ 0.5 s).

**Consequences.** The frozen core grows from ≈ 86 MB to ≈ 274 MB uncompressed (pyarrow ≈ 84 MB,
SciPy ≈ 68 MB); the measured installer size is recorded in the v0.2.0 release notes and must stay
< 200 MB. Cold start to first answer measured by the smoke test: ≈ 4 s on the development machine.
