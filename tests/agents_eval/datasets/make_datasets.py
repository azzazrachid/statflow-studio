"""Synthetic datasets for the harder multi-agent benchmark scenarios (seed 2027). Run once; CSVs committed."""

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
rng = np.random.default_rng(2027)

# Repeated measures, wide format: the same 60 students before and after a course.
n = 60
before = rng.normal(50, 10, n)
pd.DataFrame(
    {
        "student_id": range(1, n + 1),
        "score_before": before.round(2),
        "score_after": (before + 4 + rng.normal(0, 3, n)).round(2),
    }
).to_csv(HERE / "repeated_wide.csv", index=False)

# Repeated measures, long format: 40 students measured three times (no paired wide columns).
rows = []
for sid in range(1, 41):
    base = rng.normal(50, 8)
    for tp in (1, 2, 3):
        rows.append(
            {"student_id": sid, "timepoint": tp, "score": round(base + 2 * (tp - 1) + rng.normal(0, 2), 2)}
        )
pd.DataFrame(rows).to_csv(HERE / "repeated_long.csv", index=False)

# Leakage: deposit_paid is decided after admission and almost copies it.
n = 200
application = rng.normal(50, 12, n)
interview = rng.normal(50, 12, n)
admission = (0.5 * application + 0.5 * interview + rng.normal(0, 8, n) > 52).astype(int)
deposit = np.where(rng.random(n) < 0.05, 1 - admission, admission)
pd.DataFrame(
    {
        "admission": admission,
        "application_score": application.round(2),
        "interview_score": interview.round(2),
        "deposit_paid": deposit,
    }
).to_csv(HERE / "leakage.csv", index=False)

# Very small, strongly skewed groups: a t-test's normality assumption is not credible.
pd.DataFrame(
    {
        "group": ["A"] * 9 + ["B"] * 9,
        "score": [1.1, 1.4, 1.2, 2.0, 1.3, 1.8, 1.1, 2.6, 1.5, 3.9, 4.4, 3.5, 5.1, 4.0, 6.2, 3.8, 4.7, 5.5],
    }
).to_csv(HERE / "small_skew.csv", index=False)

# Ordinal 5-point satisfaction by group (mostly 4-5 in B, 2-3 in A).
pd.DataFrame(
    {
        "group": ["A"] * 80 + ["B"] * 80,
        "satisfaction": list(rng.choice([2, 3, 3, 4], 80)) + list(rng.choice([4, 5, 5, 4], 80)),
    }
).to_csv(HERE / "likert.csv", index=False)

# Confounding: students with lower prior scores are more likely to get tutoring.
n = 220
prior = rng.normal(50, 10, n)
tutoring = np.where(rng.random(n) < 1 / (1 + np.exp((prior - 48) / 6)), "Yes", "No")
final = 0.8 * prior + np.where(tutoring == "Yes", 3.0, 0.0) + rng.normal(0, 5, n)
pd.DataFrame({"prior_score": prior.round(2), "tutoring": tutoring, "final_grade": final.round(2)}).to_csv(
    HERE / "confounding.csv", index=False
)

# Rare outcome: about 7% admitted, two predictors.
n = 180
aptitude = rng.normal(50, 10, n)
motivation = rng.normal(50, 10, n)
p = 1 / (1 + np.exp(-(-6.5 + 0.05 * aptitude + 0.03 * motivation)))
admission = (rng.random(n) < p).astype(int)
pd.DataFrame(
    {"admission": admission, "aptitude": aptitude.round(2), "motivation": motivation.round(2)}
).to_csv(HERE / "rare.csv", index=False)

# Monthly sales with trend and seasonality (dependent observations).
months = np.arange(1, 37)
sales = 100 + 1.5 * months + 12 * np.sin(months * np.pi / 6) + rng.normal(0, 4, 36)
pd.DataFrame({"month": months, "sales": sales.round(2)}).to_csv(HERE / "timeseries.csv", index=False)
