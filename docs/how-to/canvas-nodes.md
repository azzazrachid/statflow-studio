# Nodes on the canvas, run policy and who set what

*New in 0.5.0-2 (Stage 2 preview).*

## What a node shows

![Redesigned nodes: status badge, key number, settings on the node](../assets/screenshots/node-redesign.png)

- **Title**: double-click it to give the node your own name; the node type stays visible underneath.
- **Status badge**: *Not configured* (a required setting is missing), *Ready*, *Running*, *Done · 11 ms*,
  *Up to date* (nothing changed: the saved result is shown), *Changed* (settings edited since the result),
  *Waiting for ▶*, *Check warnings* or *Needs attention*. Hover over it for an explanation.
- **Key number**: the statistic people look for first, from the real result (AUC, p, r, ρ or the mean).
- **Essential settings**: on an unselected node, a short summary (*Variable: study_hours*). Select the node
  to change them right on the canvas; the same checks as in the inspector mark a wrong value on its field.
  Colours, titles and every other setting stay in the inspector.
- **Footer**: cases used and left out, the random seed when there is one, **?** (help in the inspector) and
  **▶** (run this node now).
- **Ports** are coloured by what flows through them: table (blue), result (green), chart (orange), text
  (pink). Their tooltip names the type. A connection that does not fit is refused with the reason, for
  example "a result output cannot go into a table input", or "that connection would make a loop".

*Node size* in the toolbar switches between compact, standard and expanded nodes for the whole project.

## Look-only changes are instant

Changing a colour, a title, an axis label, the y scale or a reference line redraws the chart from the saved
result: nothing is recomputed, and the badge stays *Up to date*. Settings that change the numbers (variable,
binning rule, groups…) recompute as before.

## Run policy: automatic or manual

![Run policy switch next to Run](../assets/screenshots/run-policy.png)

- **Auto** (default): results update a moment after every change.
- **Manual**: light steps still update by themselves. Heavy ones wait for you: nodes whose manifest declares
  `cost: heavy`, and every node fed with more than 100,000 rows. They show *Waiting for ▶*; press **▶** on
  the node, or **Run** for everything. Results already computed are shown, never held back.

The choice is saved in the project.

## Who set each setting

In the inspector, a small marker next to a setting's name says who set it: **you** or **AI** (the Flow Guide),
with the date and time in its tooltip. Settings without a marker still have their default. The markers are
saved in the project and never change results.
