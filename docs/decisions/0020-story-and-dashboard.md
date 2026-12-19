# 0020 — Story Mode and Dashboard Builder quote executed nodes only

**Context.** §7.1 items 8–10 ask for a story (context → question → key finding → evidence → implication →
action) with every sentence linked to its node and number, an audience switch, and a dashboard with KPI
suggestions and misleading-chart warnings. §2.3 forbids invented numbers.

**Decision — story.** `statflow_core.story.build_story()` returns six sections of sentences. Each sentence
is either the user's own words (context, question, action; no node) or text from one executed node: the
report's answer, explanation or APA text, or a short template filled with that report's values (effect
size with its conventional magnitude word, n, assumption-check counts). A sentence carries its node id
and the value keys it quotes. The key finding defaults to the clear result with the smallest p (p < .05),
else the first analysis; the user can pick another. Implications are fixed, cautious templates chosen by
p and effect size ("not proof that there is none" for p ≥ .05; "very small, may not matter" for a
negligible significant effect; "an association, not a cause" for observational methods). When the user
gives no action, a cautious suggestion is shown in italics as a *suggestion to edit*.

Audiences change what is quoted, not the numbers: **teacher** — APA text, explanation, effect, checks,
notes; **manager** — explanation, effect, notes; **executive** — the answer, one effect sentence and one
chart; **public** — the answer and an everyday sentence without statistical terms.

**Decision — dashboard.** KPI tiles are suggested from executed nodes only: rows read, descriptive means
(with n), effect sizes, reliability α, adjusted R², the Data Quality Score. Chart nodes record the cases
they used in `usermeta.statflow.n`. `chart_warnings(spec)` inspects any Vega-Lite spec for: bars/areas
whose quantitative axis does not start at zero, independent y-axes (dual axis), pies with more than six
slices, 3-D marks or descriptions, and an unknown n (aggregated rows are never counted as cases). The
dashboard's "Zoom the axis" option exists so users can see the warning and its reason.

**Export.** Both are written as one self-contained HTML file (charts as PNGs rendered by the UI), with a
"Made with StatFlow Studio" footer that the user can switch off. Story inputs and dashboard choices are
saved in the project file (`ui`).

**Consequences.** Stories are only as rich as the reports; there is no free-text generation. The four
chart nodes moved to version 1.1.0 (their outputs changed), which invalidates cached chart results once.
