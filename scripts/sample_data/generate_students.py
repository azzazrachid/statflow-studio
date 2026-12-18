"""Generate the synthetic 'students' sample dataset used in StatFlow tutorials and tests (seed fixed)."""
import numpy as np
import pandas as pd

rng = np.random.default_rng(2027)
n = 300
gender = rng.choice(["Female", "Male"], n)
age = rng.integers(18, 31, n)
track = rng.choice(["Day", "Evening", "Online"], n, p=[0.5, 0.25, 0.25])
on_campus = rng.choice(["Yes", "No"], n, p=[0.4, 0.6])
tutoring = rng.choice(["Yes", "No"], n, p=[0.45, 0.55])
study_hours = np.clip(rng.normal(12, 4, n) + (tutoring == "Yes") * 1.5, 1, 30).round(1)
attendance = np.clip(rng.normal(80, 10, n), 40, 100).round(0)
math_score = np.clip(35 + 1.6 * study_hours + 0.2 * attendance + rng.normal(0, 8, n), 0, 100).round(0)
final_grade = np.clip(4 + 0.25 * study_hours + 0.06 * attendance + (tutoring == "Yes") * 1.2
                      + (track == "Evening") * -0.6 + rng.normal(0, 2, n), 0, 20).round(2)
satisfaction = np.where(final_grade > 13, rng.choice(["Medium", "High"], n, p=[0.4, 0.6]),
                        rng.choice(["Low", "Medium", "High"], n, p=[0.35, 0.45, 0.2]))
study_mode = rng.choice(["Alone", "Group"], n)
df = pd.DataFrame(dict(student_id=[f"S{i:03d}" for i in range(1, n + 1)], gender=gender, age=age, track=track,
                       on_campus=on_campus, tutoring=tutoring, study_hours=study_hours, attendance=attendance,
                       math_score=math_score, final_grade=final_grade, satisfaction=satisfaction, study_mode=study_mode))
df.loc[rng.choice(n, 6, replace=False), "final_grade"] = np.nan      # missing values for the cleaning tutorial
df.loc[rng.choice(n, 3, replace=False), "study_hours"] = [58.0, 61.5, 70.0]  # outliers
df.to_csv("students.csv", index=False)
print(df.shape)
