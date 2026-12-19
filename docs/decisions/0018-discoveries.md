# 0018 — Discoveries are exploratory and FDR-controlled

**Context.** §6.1 asks for a "variable reward": a few interesting patterns in the data — without
p-hacking or presenting chance findings as results (§6.3: gamification never rewards running more tests).

**Decision.** `statflow_core.insights.discover(df)` tests every suitable pair once:
numeric × numeric with Spearman's ρ; categorical (2–8 levels, ≥ 5 cases each) × numeric with Welch's t
(2 groups, Cohen's d) or one-way ANOVA (η²); categorical × categorical with χ² (Cramér's V, skipped when
expected counts are too small). Identifiers, columns with > 50 % missing, numeric columns with ≤ 5 values
(single Likert items) and pairs of items of the same scale are excluded. **Benjamini–Hochberg is applied
over all tests run**; a pattern is shown only if q < .05 **and** the effect reaches a floor (|ρ| ≥ .2,
|d| ≥ .3, η² ≥ .04, V ≥ .15). At most three are shown, strongest first, each labelled *Exploratory* with
the number of tests behind it; "nothing stands out" is presented as a useful result. Each discovery offers
the node that analyses it properly (plus a chart), which then goes through the normal checks.

**Consequences.** Results are reproducible (no sampling) and limited to ≈ 30 numeric and 15 categorical
columns. The floors and limits are documented judgements, tested on pure noise (no discoveries).
