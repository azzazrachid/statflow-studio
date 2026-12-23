# StatFlow-Bench

Fifty natural-language data-analysis questions, each with its dataset, the expected analysis
plan, the reference statistical methods and the warnings a good answer should give. It is meant to
evaluate AI assistants and visual analytics tools for statistics, not only StatFlow Studio.

## Contents

| Path | What |
|---|---|
| `scenarios/S001-S050.yaml` | one scenario per file (see the fields below) |
| `data/` | the CSV datasets the scenarios use |
| `manifest.json` | file list with SHA-256 hashes and the licence |

A scenario:

```yaml
id: S001
category: descriptive        # descriptive, two_groups, three_plus_groups, association, regression,
                             # survey, must_warn
dataset: data/students.csv
question: Describe the final grades.
expected_plan:               # what the question asks for
  goal: describe
  outcome: final_grade
expected_methods:            # node types that answer it (the reference analyses)
  - explore.describe
accepted_alternatives: []    # other defensible answers
must_mention: []             # concepts a good explanation covers
must_warn: []                # pitfalls an answer must flag (e.g. causality, small sample)
language: en
```

## How to use it

For each scenario, give the question and its dataset to the tool, then score:

1. **Plan** - did it identify the same goal and variables as `expected_plan`?
2. **Method** - did it choose a method in `expected_methods + accepted_alternatives`?
3. **Warnings** - did it flag everything in `must_warn`?
4. **Grounding** - are the numbers in its explanation really in the computed results?

Report the counts per category and the misses by id. The questions are in English; some tools accept
other languages, which this benchmark does not test.

## Provenance

The scenarios are Appendix D of the StatFlow Studio specification and are also run as the project's
Flow Guide evaluation (`scripts/guide_eval`). The datasets are synthetic sample data generated for the
project (no real people). Regenerate this folder with:

```
uv run python scripts/bench/build_statflow_bench.py
```

## Licence

CC BY 4.0 - see [LICENSE](LICENSE). If you use it, cite StatFlow Studio
(https://github.com/azzazrachid/statflow-studio).
