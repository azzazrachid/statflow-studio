# Results and assumption checks

Every analysis in StatFlow answers in **three layers**. Choose how much you want to see with the
*Answer · Explained · Full details* switch above the result (StatFlow remembers your choice).

1. **In plain words** — one sentence that answers your question.
2. **Explained** — what the numbers mean, with the effect size in words.
3. **Full details** — the APA-style report line, APA tables (Copy for Word keeps the formatting; the
   download button saves a CSV), charts and references.

All text is filled from the actual results of your data; nothing is written by hand or by a language
model.

## Traffic lights

Each method checks its own assumptions and shows one light per check:

| Light | Meaning |
|---|---|
| 🟢 green | The assumption looks fine. |
| 🟠 amber | Worth a look, but the result is usually still reliable (e.g. large groups). |
| 🔴 red | The result may be misleading — StatFlow suggests a better method under **Use instead**. |
| ⚪ grey | Could not be checked (too few values). |

The worst light also appears as a badge on the node in the canvas.

## What is checked

| Check | Used by | Rule |
|---|---|---|
| Normality in each group | t-tests, ANOVA, regression residuals | Shapiro–Wilk per group (random sample of 5,000 above that). p < .05 is **red** when a group has n < 30, **amber** when every group has n ≥ 30 (the central limit theorem protects the mean). |
| Equal spread | Student t-test, classic ANOVA | Brown–Forsythe test (Levene centred on the median). Red only when the method requires equal spread; Welch's versions (the default) allow unequal spread, so the light stays green. |
| Extreme values | group comparisons | Values beyond 3 × IQR from the quartiles. Amber, with a link to Box plot and the Outliers node. |
| Enough data per cell | chi-square | Cochran's rule: green if every expected count ≥ 5; amber if all ≥ 1 and at most 20 % below 5; otherwise red (use Fisher's exact test or merge categories). |
| Even spread of errors | linear regression | Breusch–Pagan test; amber if p < .05. |
| Multicollinearity | regressions | Largest VIF: < 5 green, 5–10 amber, > 10 red. |
| Influential rows | linear regression | Cook's distance: red if any ≥ 1; amber if more than 5 % of rows exceed 4/n. |
| Sample size | linear regression | Amber with fewer than 10 rows per predictor. |
| Enough events per predictor | logistic regression | Amber with fewer than 10 cases of the rarer outcome per coefficient. |

## Use instead

When a check is red, StatFlow proposes an alternative that does not need the failed assumption (for
example Mann–Whitney instead of the t-test for small, skewed groups). Clicking it adds that node with the
same variables, so you can compare both results side by side.

## Data quality fixes

The **Data quality check** proposes fixes (remove duplicates, mark missing codes, clean labels…). A fix
is never applied silently: clicking it inserts a visible preparation node right after your data, and every
connected step then uses the cleaned data. Undo (Ctrl+Z) removes it again. How the score is computed:
[ADR 0013](https://github.com/azzazrachid/statflow-studio/blob/main/docs/decisions/0013-data-quality-score.md).

## How exact are the numbers?

Every statistics node is compared with R; see [Reference validation](../benchmarks/reference_validation.md).
