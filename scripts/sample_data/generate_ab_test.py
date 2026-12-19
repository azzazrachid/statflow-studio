"""Generate sample_data/ab_test.csv: a synthetic website A/B test (seed 2027).

2 000 visitors are split at random between page A and page B. Page B converts slightly better
(≈ 12 % vs ≈ 9.5 %) and keeps visitors a little longer. The data are invented for teaching.

Run:  uv run python scripts/sample_data/generate_ab_test.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

N = 2000
SEED = 2027
OUT = Path(__file__).resolve().parents[2] / "sample_data" / "ab_test.csv"


def main() -> None:
    rng = np.random.default_rng(SEED)
    variant = rng.choice(["A", "B"], size=N)
    device = rng.choice(["Desktop", "Mobile", "Tablet"], size=N, p=[0.45, 0.45, 0.10])
    p = np.where(variant == "B", 0.12, 0.095) * np.where(device == "Mobile", 0.9, 1.1)
    converted = np.where(rng.random(N) < p, "Yes", "No")
    seconds = rng.lognormal(mean=np.where(variant == "B", 4.05, 3.95), sigma=0.55)
    df = pd.DataFrame(
        {
            "visitor_id": [f"V{i:05d}" for i in range(1, N + 1)],
            "variant": variant,
            "device": device,
            "time_on_page": np.round(seconds, 1),
            "converted": converted,
        }
    )
    df.to_csv(OUT, index=False, lineterminator="\n")
    print(f"wrote {OUT} ({len(df)} rows)")


if __name__ == "__main__":
    main()
