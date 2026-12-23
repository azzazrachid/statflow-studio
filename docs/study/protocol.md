# Study protocol (Phase 4)

The evaluation protocol of the thesis (24 participants, tasks T1–T5, StatFlow vs jamovi). Study Mode
implements it; this page defines the tasks so they can be reviewed before data collection.

## Design
- **Within-participant**: each participant does the five tasks in **both** conditions (StatFlow Studio and
  the external tool, jamovi), in a counterbalanced order, so the comparison is paired (paired t-test /
  Wilcoxon in the generated analysis project).
- Each (participant, condition) is one Study Mode **session** (`P-XXXXXX_statflow.json` and
  `P-XXXXXX_external.json`): the participant code is reused for the second condition, which keeps its
  profile and consent. The merged dataset has two rows per participant, and the analysis project pivots
  them into one row per participant before the paired tests.
- Two **sets** (A / B) with the same task types on different variables, counterbalanced across the two
  conditions and across participants, so participants cannot copy each other's answers.
- Every participant does the same five task types in order: T1 group comparison, T2 association,
  T3 regression, T4 modification of an existing analysis, T5 reproduction of a shared project.
- Time is measured by the Study Mode timer (the same window for both conditions, "external tool" mode
  included); interactions are counted by the interface (undoable actions during the task).

## Tasks
| Id | Type | Set A | Set B | Success criterion |
|---|---|---|---|---|
| T1 | Group comparison | tutoring → final grade (students.csv) | gender → math score (students.csv) | The workflow contains a two-group test of the named outcome and groups |
| T2 | Association | track × satisfaction (students.csv) | study mode × satisfaction (students.csv) | The workflow contains a chi-square test of the two named variables |
| T3 | Regression | final grade ~ study hours + attendance + tutoring | math score ~ study hours + attendance + age | The workflow contains a linear regression with exactly those predictors |
| T4 | Modification | compare_groups.sflow: outcome → math score | relationships.sflow: add math score to the regression | The modified node has the target parameters |
| T5 | Reproduction | thesis_chapter4.sflow | questionnaire.sflow | Every node runs and the outputs are identical (same hashes) |

The reference analyses are stored with the task (`core/statflow_core/study/tasks.py`); the exact
reference values are computed by running them on the datasets, never written by hand.

## Measures
- Per task: time (seconds), interaction count, methods used (node types), result fingerprint
  (SHA-256 of the quoted values), success, and for T5 identical re-run.
- Questionnaires: SUS (Brooke's score, grade on the Sauro & Lewis curved scale), raw NASA-TLX (mean of the six scales, performance anchored 0 = perfect to 100 = failure as on the standard form),
  perceived transparency (mean of 8 items), comprehension quiz (number correct).
- Export: one CSV per participant and condition, a merged dataset and a data dictionary; no name,
  e-mail or free text from the participant's data is ever written. The quiz answers are free text: they
  stay in the local session file only (never in the CSV), and only the 0/1 score per item is exported.
- The generated analysis project (`study_analysis.sflow`) reads the merged CSV, pivots each outcome by
  condition and runs a paired t-test and a Wilcoxon test per outcome (SUS, NASA-TLX, transparency, total
  task time), then one Holm correction over the eight p-values; its R script is generated from the same
  workflow.

## Anonymisation
The participant code is generated (`P-XXXXXX`) and cannot be traced back to a person; the profile only
holds broad bands. Sessions are saved on the participant's own computer under the user data directory.
