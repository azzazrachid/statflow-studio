# 5-minute quick start

**What you will achieve:** describe a dataset and look at a distribution, without writing code.
**Time needed:** 5 minutes.

1. **Start StatFlow Studio.** The home screen offers three choices: *Open my data*, *Try with sample data*
   and *Start from a template* (coming later).
2. **Click "Try with sample data".** Two connected nodes appear on the canvas: **Read CSV** (the file
   `students.csv`: 300 synthetic students, 12 variables) and **Describe**. They run automatically.
3. **Click the Describe node.** The *Inspector* on the right shows:
    - *In words* — one sentence per variable (mean, SD, median, n, missing values), written only from
      computed numbers;
    - the summary table (n, missing, mean, SD, SE, min, quartiles, max, skewness, kurtosis).
4. **Add a histogram.** Under *Suggested next*, click **Histogram**. It is connected to the data and shows
   the first numeric variable. Choose **study_hours** in *Variable*: three bars far to the right reveal
   extreme values (58, 61.5 and 70 hours a week) — something to check before any test.
5. **Save your work** with **Save** (`Ctrl+S`). The `.sflow` file stores the workflow and a fingerprint of
   every result; re-opening it later gives identical results.

!!! tip "Your own data"
    Click **Open data** (or drop a `.csv` file on the window). Files using `;` as separator and `,` as
    decimal mark (French/Arabic Excel) are supported: open *Advanced settings* of Read CSV if needed.

Next: [interface tour](interface.md).
