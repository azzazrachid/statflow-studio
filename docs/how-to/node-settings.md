# Node settings: levels, checks and old projects

*New in 0.5.0-1 (Stage 1 preview).*

## Four levels of settings

Each node's settings are grouped by how often you need them:

| Level | Where | Example (Histogram) |
|---|---|---|
| **Essential** | always shown first | variable, binning rule, bar colour, title |
| **Standard** | always shown | group by, y axis, smoothed and normal curves, axis labels, grid |
| **Advanced** | under *Advanced settings* (closed) | border colour, opacity, mean and median lines, note |
| **Expert** | under *Expert settings* (closed) | rarely needed method options |

A closed group opens by itself when one of its settings has a problem. Settings that do not apply are hidden.
For example, *Number of bars* appears only when the binning rule is *Fixed number of bars*.

![Histogram settings: variable, groups, binning rule, curves and colour](../assets/screenshots/histogram-settings.png)

## Problems are shown on the exact field

Settings are checked as you type, by the same rules the engine uses before it runs a node, and that the Flow
Guide uses before it changes anything. A wrong value is marked on its own field, with the reason in your
language:

![A value out of range: "The smallest allowed value is 1." under Number of bars](../assets/screenshots/field-validation.png)

The checks cover:

- values of the wrong type and values outside the allowed range;
- choices that are not in the list and required settings left empty;
- columns that are missing or of the wrong kind. The *Outcome* of a t-test must be numeric, and a group can be a
  category or a numeric code with at most 12 values.

You can type a confidence level as `0.9`, `0,9` or `90%`.

## Column lists before the first run

The column lists show the columns that actually reach the node, even before anything has run.
*Filter rows* and *Sort rows* keep all columns, and *Select and rename columns* keeps the ones you chose.
StatFlow reads them from the data steps (from its cache when it can) and never runs the analysis to fill a list.

## Histogram (version 2)

![Histogram by group: one panel per track with the same intervals, and a smoothed curve](../assets/screenshots/histogram-groups.png)

- **Binning rule**: *Automatic*, the default, takes the larger of the Sturges and Freedman–Diaconis rules, as
  version 1 did. The other choices are *Freedman–Diaconis*, *Sturges*, *Scott*, a fixed number of bars, or a fixed
  bar width.
- **Group by**: one panel per group, all with the same intervals, stacked so the shapes are easy to compare.
- **Y axis**: number of observations, percentage, or density (the bars' areas add up to 1).
- **Curves**: a smoothed curve (kernel density) and the normal curve with the same mean and SD. They are drawn
  in the y axis' unit.
- **Look**: bar and border colour, with colour-blind-safe swatches; opacity; title; axis labels; grid; lines
  at the mean and median; a note under the title.

## Other updated nodes

- **Read CSV**:
    - *Codes that mean 'missing'* (for example `-99, 999`) turns those values into missing values, and the
      result sentence says how many.
    - *Lines to skip at the top* skips titles or notes above the column names.
    - The result details show the file's name, size, date and SHA-256 fingerprint.
- **Describe**:
    - an optional confidence interval of the mean, computed like R's `t.test`, at the level you choose;
    - *Decimals* rounds the table.
- **t-test** and **logistic regression**: their settings now use the four levels. The confidence level accepts
  `90%`.

## Old projects give the same results

Projects saved before this version open unchanged. When a node has new settings, StatFlow translates the old
ones first:

- A version 1 histogram with *Number of bars* 0 ("automatic") becomes the *Automatic* rule.
- A version 1 histogram with *Number of bars* 12 becomes a fixed number of 12 bars.

The inspector shows the translated settings. A regression test runs every built-in template and checks
that numbers, tables and sentences are the same as before this phase.
