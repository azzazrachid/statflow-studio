# Code parity

Does the code StatFlow shows for a node reproduce what StatFlow computed? Each case below runs the
node, then runs the node's generated Python and R code on the same data with the same settings, and
compares the numbers (or the whole output table). *Exact* means a relative difference of at most
1e-8. *Approximate* and *Not verified yet* are measured here but never fail the suite.

Generated 2026-12-22 16:06 UTC by `scripts/metrics/parity_report.py` · StatFlow 1.0.0 · Python 3.12.13 · R version 4.6.2 (2026-10-29 ucrt) · psych 2.6.9 · tidyr 1.3.2 · Windows 11.

**48 cases, 94 script runs, 0 claim(s) not met.**

## Declared levels

| Node | Python | R |
|---|---|---|
| Cross-tabulation (`explore.crosstab`) | Exact | Exact |
| Frequencies (`explore.frequencies`) | Exact | Exact |
| Read CSV (`io.read_csv`) | Exact | Exact |
| Clean text (`prep.clean_text`) | Exact when case = lower | Exact when case = lower |
| Compute new variable (`prep.compute`) | Exact | Exact |
| Convert types (`prep.convert_types`) | Exact when to = number | Exact when to = number |
| Filter rows (`prep.filter`) | Exact | Exact |
| Handle missing values (`prep.missing_values`) | Exact when strategy = ['drop_rows', 'mean', 'median'] | Exact when strategy = ['drop_rows', 'mean', 'median'] |
| Handle outliers (`prep.outliers`) | Exact when method = iqr, action = ['flag', 'remove']; Exact when method = zscore, action = missing | Exact when method = iqr, action = ['flag', 'remove']; Exact when method = zscore, action = missing |
| Reshape (wide to long) (`prep.pivot_longer`) | Exact when drop_missing = False | Exact when drop_missing = False |
| Recode values (`prep.recode`) | Exact when other = keep | Exact when other = keep |
| Remove duplicate rows (`prep.remove_duplicates`) | Exact when keep = first | Exact when keep = first |
| Select and rename columns (`prep.select_columns`) | Exact | Exact |
| Sort rows (`prep.sort`) | Exact | Exact |
| Compare several groups (one-way ANOVA) (`stats.anova_oneway`) | Exact | Exact |
| Are two categories related? (chi-square) (`stats.chi_square`) | Exact | Exact |
| Correlation (`stats.correlation`) | Exact | Exact |
| Decision tree (`stats.decision_tree`) | Exact | Approximate |
| Compare several groups (Kruskal–Wallis) (`stats.kruskal_wallis`) | Exact | Exact |
| Linear regression (`stats.linear_regression`) | Exact | Exact |
| Logistic regression (yes/no outcome) (`stats.logistic_regression`) | Exact | Tolerance 1e-06 when mode = explain; Approximate when mode = predict |
| Compare two groups (Mann–Whitney) (`stats.mann_whitney`) | Exact | Exact |
| Sample size and power (`stats.power`) | Tolerance 1e-06 when test = ['t_two', 't_paired'] | Tolerance 1e-05 when test = ['t_two', 't_paired'] |
| Survival analysis (`stats.survival`) | Approximate | Tolerance 0.001 |
| Compare two groups (t-test) (`stats.t_test_independent`) | Exact | Exact |
| Compare with a value (one-sample t-test) (`stats.t_test_one_sample`) | Exact | Exact |
| Before and after (paired t-test) (`stats.t_test_paired`) | Exact | Exact |
| Before and after (Wilcoxon signed-rank) (`stats.wilcoxon`) | Exact | Exact |
| Scale reliability (Cronbach's α, McDonald's ω) (`survey.reliability`) | Exact | Exact |
| Reverse-code items (`survey.reverse_items`) | Exact when mode = new | Exact when mode = new |
| Scale score (`survey.scale_score`) | Exact when method = mean | Exact when method = mean |
| Histogram (`viz.histogram`) | Exact | Exact when bins_rule = ['count', 'width']; Approximate |

Nodes not listed have no parity case yet: the code inspector marks their code *Not verified yet*.

## Measured differences

| Case | Node | Language | Level for these settings | Largest relative difference | Result |
|---|---|---|---|---|---|
| t_test_welch | `stats.t_test_independent` | python | Exact | 0 | met |
| t_test_welch | `stats.t_test_independent` | r | Exact | 0 | met |
| t_test_student_less | `stats.t_test_independent` | python | Exact | 0 | met |
| t_test_student_less | `stats.t_test_independent` | r | Exact | 0 | met |
| t_test_one_sample | `stats.t_test_one_sample` | python | Exact | 0 | met |
| t_test_one_sample | `stats.t_test_one_sample` | r | Exact | 0 | met |
| t_test_paired | `stats.t_test_paired` | python | Exact | 0 | met |
| t_test_paired | `stats.t_test_paired` | r | Exact | 0 | met |
| anova_auto | `stats.anova_oneway` | python | Exact | 0 | met |
| anova_auto | `stats.anova_oneway` | r | Exact | 0 | met |
| anova_welch | `stats.anova_oneway` | python | Exact | 0 | met |
| anova_welch | `stats.anova_oneway` | r | Exact | 0 | met |
| chi_square | `stats.chi_square` | python | Exact | 0 | met |
| chi_square | `stats.chi_square` | r | Exact | 0 | met |
| chi_square_yates | `stats.chi_square` | python | Exact | 0 | met |
| chi_square_yates | `stats.chi_square` | r | Exact | 0 | met |
| correlation_pearson | `stats.correlation` | python | Exact | 0 | met |
| correlation_pearson | `stats.correlation` | r | Exact | 0 | met |
| correlation_spearman | `stats.correlation` | python | Exact | 0 | met |
| correlation_spearman | `stats.correlation` | r | Exact | 0 | met |
| mann_whitney | `stats.mann_whitney` | python | Exact | 0 | met |
| mann_whitney | `stats.mann_whitney` | r | Exact | 0 | met |
| wilcoxon | `stats.wilcoxon` | python | Exact | 0 | met |
| wilcoxon | `stats.wilcoxon` | r | Exact | 0 | met |
| kruskal_wallis | `stats.kruskal_wallis` | python | Exact | 0 | met |
| kruskal_wallis | `stats.kruskal_wallis` | r | Exact | 0 | met |
| linear_regression | `stats.linear_regression` | python | Exact | 0 | met |
| linear_regression | `stats.linear_regression` | r | Exact | 0 | met |
| logistic_explain | `stats.logistic_regression` | python | Exact | 0 | met |
| logistic_explain | `stats.logistic_regression` | r | Tolerance 1e-06 | 7.2e-07 | met |
| logistic_predict | `stats.logistic_regression` | python | Exact | 0 | met |
| logistic_predict | `stats.logistic_regression` | r | Approximate |  | skipped: no r comparison in this case |
| power_t | `stats.power` | python | Tolerance 1e-06 | 6.2e-09 | met |
| power_t | `stats.power` | r | Tolerance 1e-05 | 2.4e-06 | met |
| frequencies | `explore.frequencies` | python | Exact | 0 | met |
| frequencies | `explore.frequencies` | r | Exact | 0 | met |
| crosstab | `explore.crosstab` | python | Exact | 0 | met |
| crosstab | `explore.crosstab` | r | Exact | 0 | met |
| filter | `prep.filter` | python | Exact | 0 | met |
| filter | `prep.filter` | r | Exact | 0 | met |
| sort | `prep.sort` | python | Exact | 0 | met |
| sort | `prep.sort` | r | Exact | 0 | met |
| select_columns | `prep.select_columns` | python | Exact | 0 | met |
| select_columns | `prep.select_columns` | r | Exact | 0 | met |
| compute | `prep.compute` | python | Exact | 0 | met |
| compute | `prep.compute` | r | Exact | 0 | met |
| recode | `prep.recode` | python | Exact | 0 | met |
| recode | `prep.recode` | r | Exact | 0 | met |
| missing_drop | `prep.missing_values` | python | Exact | 0 | met |
| missing_drop | `prep.missing_values` | r | Exact | 0 | met |
| missing_median | `prep.missing_values` | python | Exact | 0 | met |
| missing_median | `prep.missing_values` | r | Exact | 0 | met |
| remove_duplicates | `prep.remove_duplicates` | python | Exact | 0 | met |
| remove_duplicates | `prep.remove_duplicates` | r | Exact | 0 | met |
| outliers_flag | `prep.outliers` | python | Exact | 0 | met |
| outliers_flag | `prep.outliers` | r | Exact | 0 | met |
| outliers_remove | `prep.outliers` | python | Exact | 0 | met |
| outliers_remove | `prep.outliers` | r | Exact | 0 | met |
| clean_text | `prep.clean_text` | python | Exact | 0 | met |
| clean_text | `prep.clean_text` | r | Exact | 0 | met |
| pivot_longer | `prep.pivot_longer` | python | Exact | 0 | met |
| pivot_longer | `prep.pivot_longer` | r | Exact | 0 | met |
| histogram_auto | `viz.histogram` | python | Exact | 0 | met |
| histogram_auto | `viz.histogram` | r | Approximate | ∞ (differs) | measured |
| histogram_count | `viz.histogram` | python | Exact | 0 | met |
| histogram_count | `viz.histogram` | r | Exact | 0 | met |
| histogram_width | `viz.histogram` | python | Exact | 0 | met |
| histogram_width | `viz.histogram` | r | Exact | 0 | met |
| reliability | `survey.reliability` | python | Exact | 0 | met |
| reliability | `survey.reliability` | r | Exact | 0 | met |
| scale_score | `survey.scale_score` | python | Exact | 0 | met |
| scale_score | `survey.scale_score` | r | Exact | 0 | met |
| reverse_items | `survey.reverse_items` | python | Exact | 0 | met |
| reverse_items | `survey.reverse_items` | r | Exact | 0 | met |
| convert_number | `prep.convert_types` | python | Exact | 0 | met |
| convert_number | `prep.convert_types` | r | Exact | 0 | met |
| power_t_power | `stats.power` | python | Tolerance 1e-06 | 0 | met |
| power_t_power | `stats.power` | r | Tolerance 1e-05 | 2.7e-06 | met |
| power_paired | `stats.power` | python | Tolerance 1e-06 | 1.7e-08 | met |
| power_paired | `stats.power` | r | Tolerance 1e-05 | 2.3e-06 | met |
| read_csv | `io.read_csv` | python | Exact | 0 | met |
| read_csv | `io.read_csv` | r | Exact | 0 | met |
| anova_classic | `stats.anova_oneway` | python | Exact | 0 | met |
| anova_classic | `stats.anova_oneway` | r | Exact | 0 | met |
| correlation_kendall | `stats.correlation` | python | Exact | 0 | met |
| correlation_kendall | `stats.correlation` | r | Exact | 0 | met |
| regression_categorical | `stats.linear_regression` | python | Exact | 0 | met |
| regression_categorical | `stats.linear_regression` | r | Exact | 0 | met |
| missing_mean | `prep.missing_values` | python | Exact | 0 | met |
| missing_mean | `prep.missing_values` | r | Exact | 0 | met |
| outliers_zscore_missing | `prep.outliers` | python | Exact | 0 | met |
| outliers_zscore_missing | `prep.outliers` | r | Exact | 0 | met |
| decision_tree_students | `stats.decision_tree` | python | Exact | 0 | met |
| decision_tree_students | `stats.decision_tree` | r | Approximate |  | script failed |
| survival_students | `stats.survival` | python | Approximate |  | skipped: no python comparison in this case |
| survival_students | `stats.survival` | r | Tolerance 0.001 | 0 | met |

## Why some levels are not exact

- **Decision tree, r:** rpart uses surrogate splits and its own pruning; the splits can differ even with the same limits.
- **Histogram, r:** The automatic rules use R's own hist() bins (Sturges, Freedman–Diaconis, Scott), which can differ from NumPy's. Choose a number of bars or a bar width for identical bins.
- **Logistic regression (yes/no outcome), r:** A simpler hold-out split in base R (no scaling, penalty or cross-validation): use the Python code to reproduce Predict mode.
- **Logistic regression (yes/no outcome), r:** glm() stops at its own convergence tolerance, so standard errors and p-values agree to about 6 digits.
- **Sample size and power, python:** Sample sizes are found by a numerical solver.
- **Sample size and power, r:** power.t.test() solves numerically and ignores the far tail (strict = FALSE).
- **Survival analysis, python:** The export uses lifelines when installed; StatFlow computes Kaplan–Meier with its own code.
- **Survival analysis, r:** coxph uses Efron's ties by default while the engine uses Breslow's, so Cox coefficients agree to about 3 digits; Kaplan–Meier and the log-rank test agree to machine precision.
