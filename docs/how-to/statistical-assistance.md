# Check a method, follow your data, fix a failing step

The assistant can check whether a method suits your data, explain what each step does to it, help when a
step fails, and warn you about analyses that would mislead. All of this works with AI off. The answers
come from checks StatFlow computes on your data and from its knowledge base. Nothing in the workflow
changes unless you apply a proposed change.

## "Is logistic regression appropriate?"

![The checks card: each check computed on the data with a traffic light, the knowledge base's view, and
"Nothing was changed"](../assets/screenshots/checks-card.png)

Ask in the assistant box (Ctrl+L), for example *Is logistic regression appropriate?*, *La régression
logistique est-elle adaptée ?* or *@ttest is it appropriate?*. StatFlow runs the checks for that method on
the data the step actually reads, and shows them on a card:

| Light | Meaning |
|---|---|
| Green | The check passed. |
| Amber | Worth a look. The result can still be used, but say so in the report. |
| Red | A problem that can make the result wrong. |
| Grey | Cannot be checked from the data alone (for example, whether the rows are independent). |

For a **logistic regression**, the card comes from the **Check a logistic regression** node, which runs
eight checks:

1. **Outcome balance.** Two values, and the rarer one is not too rare.
2. **Events per variable.** The number of cases of the rarer outcome per coefficient: 10 or more is the
   usual guideline, and fewer than 5 is a problem (Peduzzi et al., 1996).
3. **Separation.** No predictor splits the outcomes perfectly, and no fitted probability is exactly 0 or 1.
4. **Multicollinearity.** VIF for each predictor, compared with 5 and 10.
5. **Missing values.** How many rows are left out because of a missing value.
6. **Linearity of the logit.** The Box–Tidwell test for each positive numeric predictor (Box & Tidwell,
   1962).
7. **Influential cases.** The largest Cook's distance, and how many cases are above 4/n.
8. **Independence.** Grey unless you choose a *Cluster* column (for example, a person or class id). With
   one, StatFlow tells you whether the clusters repeat.

The node's values match R. The reference case `tests/reference/node_logistic_checks_mtcars.yaml` records the
exact R calls. For other methods (t-tests, ANOVA, correlations and others), the card shows the method's own
assumption checks.

Under the checks you see:

- **The knowledge base's view.** Whether StatFlow's rules list this method for your goal and data.
- **Alternatives.** Each is labelled *in the knowledge base* or *not in knowledge base*, and *available in
  StatFlow* when a node exists for it. StatFlow does not recommend methods it has not verified.
- **Add these checks to the canvas.** This opens a change set that adds the check node next to your
  model, reading the same data. It is applied only if you confirm.

## What happens between two steps

Ask *Explain what happens between cleaning and regression*. The assistant lists each step on the path,
with rows and columns before and after, for example *Handle outliers (300 → 300 rows, 12 → 13 columns)*.
Analysis steps say how many rows they read.

## Why is a step failing?

Ask *Why is my regression failing?* or *@hist_grade why is this not working?*. The assistant finds the
step, or asks which one if several could fail. It then explains the error in plain words: what went
wrong, why, and what to do. It also says when the cause is upstream. When a setting is out of range, it
proposes a change set that resets it to its default.

## Requests that would mislead

![The assistant declines to remove values to reach significance and suggests what to do
instead](../assets/screenshots/assistant-warning.png)

Some requests are answered with a warning instead of an action:

- **Removing values to reach significance** (*Remove the outliers so that it becomes significant*). This is
  p-hacking. The assistant declines and explains what to do instead: decide the outlier rule first, report
  a sensitivity analysis, or use a robust test.
- **Many tests without correction** (*Test all the variables against final grade*). The assistant counts
  the tests and gives the chance of at least one false positive at α = .05. It suggests a correction
  (Holm, Benjamini–Hochberg) with the *Adjust p-values* node.
- **Causal claims from observational data** (*Prove that tutoring causes better grades*). The assistant
  explains that observational data show associations, and what a causal claim would need.

## The same change for several nodes

*Apply the APA theme to all charts* (or *Applique le thème APA à tous les graphiques*) proposes one change
set for every chart. You confirm it once, and a single Undo reverts it. Charts have a **Theme** setting:
*Standard*, *APA* (no grid, black axes and text, Arial) or *Minimal*. It changes only the look, never the
numbers.

## With a model

When a model is connected (AI settings), the questions above still go to StatFlow's own checks first. The
model is used for the conversation around them, and every number it writes is checked against the computed
results. See [The assistant and the bottom panel](assistant.md).
