"""Synthetic datasets for the must-warn scenarios (seed 2027). Run once; the CSVs are committed."""

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
rng = np.random.default_rng(2027)

# n = 6: far too small for a reliable comparison
pd.DataFrame({"group": ["A", "A", "A", "B", "B", "B"], "score": [12.0, 14.5, 11.0, 15.5, 16.0, 13.5]}).to_csv(
    HERE / "tiny.csv", index=False
)

# two almost identical predictors (multicollinearity)
n = 120
x1 = rng.normal(50, 10, n)
x2 = 0.98 * x1 + rng.normal(0, 1.5, n)
y = 2 + 0.3 * x1 + rng.normal(0, 4, n)
pd.DataFrame({"x1": x1.round(2), "x2": x2.round(2), "y": y.round(2)}).to_csv(
    HERE / "collinear.csv", index=False
)
