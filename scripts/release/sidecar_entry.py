"""PyInstaller entry point for the frozen StatFlow core."""

import faulthandler
import os
import sys
import time

if __name__ == "__main__":
    # Diagnostics: STATFLOW_HANG_DUMP=<seconds> prints every thread's stack to stderr at that interval.
    if (every := os.environ.get("STATFLOW_HANG_DUMP", "")).isdigit() and sys.stderr is not None:
        faulthandler.dump_traceback_later(int(every), repeat=True, file=sys.stderr)
    # In the frozen Windows build, SciPy's BLAS extension (scipy.linalg._fblas, linked to its own OpenBLAS)
    # deadlocks when its DLL is first loaded from a worker thread — where nodes run. Loading it here, on the
    # main thread, costs ~0.5 s of cold start; everything else in SciPy/statsmodels then loads lazily.
    # (OPENBLAS_NUM_THREADS=1 does not help; verified with STATFLOW_HANG_DUMP stack dumps.)
    t0 = time.perf_counter()
    import scipy.linalg  # noqa: F401

    if os.environ.get("STATFLOW_HANG_DUMP") and sys.stderr is not None:
        print(f"preload {time.perf_counter() - t0:.2f}s", file=sys.stderr, flush=True)
    from statflow_core.__main__ import main

    main()
