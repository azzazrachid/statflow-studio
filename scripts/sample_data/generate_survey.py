"""Generate sample_data/survey.csv: a synthetic course-experience questionnaire (seed 2027).

240 respondents answer eight 5-point Likert items (1 = Strongly disagree … 5 = Strongly agree):
sat1–sat4 measure satisfaction with the course (sat3 is negatively worded and must be reverse-coded),
wl1–wl4 measure perceived workload. About 2 % of answers are missing. The data are invented for teaching.

Run:  uv run python scripts/sample_data/generate_survey.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

N = 240
SEED = 2027
OUT = Path(__file__).resolve().parents[2] / "sample_data" / "survey.csv"


def likert(z: np.ndarray) -> np.ndarray:
    """Cut a standard-normal response into five ordered categories."""
    return np.digitize(z, [-1.3, -0.45, 0.35, 1.15]) + 1


def main() -> None:
    rng = np.random.default_rng(SEED)
    faculty = rng.choice(["Sciences", "Letters", "Medicine"], size=N, p=[0.45, 0.35, 0.20])
    gender = rng.choice(["Female", "Male"], size=N, p=[0.56, 0.44])
    year = rng.choice([1, 2, 3], size=N, p=[0.4, 0.35, 0.25])
    workload = rng.normal(0, 1, N) + np.where(faculty == "Medicine", 0.6, 0.0)
    satisfaction = -0.3 * workload + rng.normal(0, 0.95, N)
    sat_loadings = [0.80, 0.72, -0.65, 0.70]  # sat3 negatively worded
    wl_loadings = [0.75, 0.68, 0.78, 0.55]
    data: dict[str, object] = {
        "respondent": [f"R{i:03d}" for i in range(1, N + 1)],
        "faculty": faculty,
        "gender": gender,
        "year": year,
    }
    for i, lam in enumerate(sat_loadings, 1):
        data[f"sat{i}"] = likert(lam * satisfaction + rng.normal(0, np.sqrt(1 - lam**2), N))
    for i, lam in enumerate(wl_loadings, 1):
        data[f"wl{i}"] = likert(lam * workload + rng.normal(0, np.sqrt(1 - lam**2), N))
    df = pd.DataFrame(data)
    items = [c for c in df.columns if c.startswith(("sat", "wl"))]
    for c in items:
        df[c] = df[c].astype("Int64")
        df.loc[rng.random(N) < 0.02, c] = pd.NA
    df["recommend"] = np.where(satisfaction + rng.normal(0, 0.8, N) > 0, "Yes", "No")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False, lineterminator="\n")
    print(f"Wrote {OUT} ({len(df)} rows)")


if __name__ == "__main__":
    main()
