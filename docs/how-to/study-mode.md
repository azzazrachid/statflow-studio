# Run a study session (research)

Study Mode is the research kit behind the thesis: it runs the five evaluation tasks, times them, collects
the questionnaires and exports anonymised data. It is hidden for normal users.

## Turn it on

Open **Settings** and click the small **Research / Study Mode** link at the bottom (or add `?study=1` to the
web address once). The command palette then offers **Study Mode**.

## Start a session

![Consent and profile](../assets/screenshots/study-consent.png)

1. Read the informed consent text and tick *I agree to take part*.
2. Choose the tool (**StatFlow Studio** or the **external tool**, jamovi) and the task set (**A** or **B**).
3. Fill the short profile (age band, gender, field, statistics experience, languages). No name or e-mail is
   ever asked.
4. Click **Start the study**: the session gets an anonymous code such as `P-7KQ4M2`.

Each (**participant**, **condition**) is one session, stored on the computer in
`%LOCALAPPDATA%\org.statflow.studio\study`. The same participant does both conditions: start the second one
with the same code and the other tool (the profile and consent are reused). Use **Resume** with a code to
continue an interrupted session.

## The five tasks

![A task with its timer](../assets/screenshots/study-task.png)

| Task | What the participant does |
|---|---|
| T1 | Compare two groups |
| T2 | Relationship between two variables |
| T3 | Explain an outcome with a regression |
| T4 | Modify an existing analysis (a template) |
| T5 | Reproduce a shared project and export the report |

For each task: **Open the task** loads the data or the template, **Start the timer** begins the measure,
and **I finished this task** stops it and records the time, the interactions, the node types used, the
result fingerprint and whether the task was done correctly (T5 also checks that the re-run is identical).

In the **external tool** condition the participant works in jamovi; the timer measures the same way and the
researcher scores the method afterwards.

## The questionnaires

![The questionnaires](../assets/screenshots/study-questions.png)

After the five tasks: **SUS** (10 items), **raw NASA-TLX** (6 scales), **perceived transparency** (8 items)
and the **comprehension quiz** (5 items, with the participant's answer and a 0/1 score per item). The SUS
score, its grade on the Sauro & Lewis curved scale, the NASA-TLX mean and the transparency mean are computed from the answers.

## Export and analysis

![The export screen](../assets/screenshots/study-done.png)

- **Export CSV** downloads the merged dataset (one row per participant and condition, a data dictionary is
  written next to it in the exports folder).
- **Build the analysis project** downloads `study_analysis.sflow` and its R script. Put
  `study_merged.csv` in the same folder and open the project: it pivots each outcome (SUS, NASA-TLX,
  transparency, total time) by condition and runs a paired t-test and a Wilcoxon test per outcome, then a
  Holm correction over the eight p-values. The R script is generated from the same workflow.
- The full protocol is in [the study protocol](../study/protocol.md).

## The usage log

**Settings → Usage log** is a separate, optional local log of HEART metrics (features used, runs, errors,
time to the first result). It is off by default, contains no data values, file names or question texts,
never leaves the computer, and can be read, exported or cleared at any time (see
[Privacy](../privacy.md)).
