"""Generate sample_data/churn.csv: synthetic customers of a subscription service (seed 2027).

800 customers with tenure, monthly charges, contract type and support calls; whether they left
(churned) depends on these through a known logistic model. The data are invented for teaching.

Run:  uv run python scripts/sample_data/generate_churn.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

N = 800
SEED = 2027
OUT = Path(__file__).resolve().parents[2] / "sample_data" / "churn.csv"


def main() -> None:
    rng = np.random.default_rng(SEED)
    contract = rng.choice(["Monthly", "One year", "Two years"], size=N, p=[0.55, 0.25, 0.20])
    tenure = np.clip(np.round(rng.gamma(2.0, 12.0, size=N)), 1, 72).astype(int)
    charges = np.round(rng.normal(65, 20, size=N).clip(20, 120), 2)
    calls = rng.poisson(1.5, size=N)
    logit = (
        -0.6
        - 0.045 * tenure
        + 0.018 * (charges - 65)
        + 0.35 * calls
        + np.select([contract == "One year", contract == "Two years"], [-0.9, -1.6], 0.0)
    )
    churned = np.where(rng.random(N) < 1 / (1 + np.exp(-logit)), "Yes", "No")
    df = pd.DataFrame(
        {
            "customer_id": [f"C{i:04d}" for i in range(1, N + 1)],
            "contract": contract,
            "tenure_months": tenure,
            "monthly_charges": charges,
            "support_calls": calls,
            "churned": churned,
        }
    )
    df.to_csv(OUT, index=False, lineterminator="\n")
    print(f"wrote {OUT} ({len(df)} rows)")


if __name__ == "__main__":
    main()
