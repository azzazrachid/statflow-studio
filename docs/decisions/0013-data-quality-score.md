# 0013 — Data Quality Score

**Context.** §6 asks for a Data Quality Score with fix nodes, understandable by a student and stable
enough to compare datasets.

**Decision.** `explore.data_quality` scores six components between 0 and 1, then
`score = floor(30·completeness + 15·uniqueness + 20·validity + 15·consistency + 10·plausibility + 10·structure)`.

| Component | Measures |
|---|---|
| completeness | share of non-missing cells |
| uniqueness | 1 − share of rows that repeat an earlier row exactly |
| validity | share of columns stored with a sensible type (numbers or dates not stored as text) |
| consistency | share of categorical columns without labels differing only by case/spaces |
| plausibility | 1 − min(1, 10 × share of numeric values beyond 3 × IQR from the quartiles) — 10 % extreme values give 0 |
| structure | share of columns that carry information (not empty, not constant) |

Rounding down means 100 only when nothing was found. Every problem becomes a check (any missing value is
at least amber) with a **fix**: a preparation node with parameters filled in, inserted visibly in the
graph — never a silent change. Advice that is not a defect (e.g. "satisfaction looks like an ordered
scale", detected from common English/French/Arabic scale words) is shown as an amber check with a fix but
does not lower the score.

**Consequences.** The weights are a documented judgement, not a standard; they are versioned with the
node (1.0.0) so scores stay comparable across projects.
