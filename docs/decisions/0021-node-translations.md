# 0021 — Node texts and result sentences in French and Arabic

**Context.** Phase 3 asks for the whole app in English, French and Arabic. The UI strings already were
(i18next, key parity tested). Node manifests (names, parameter labels, help) and the sentences of results
were English only, because they come from the engine.

**Decision.** Each node may carry `i18n/<lang>.yaml` next to its `node.yaml` (built-in nodes have `fr` and
`ar`; plugins may add them). A file holds `name`, `inputs`/`outputs` port labels, `parameters`
(`label`, `description`, `option_labels`), `help` (summary, plain, when to use, when not, example) and an
`interpretation_template` with the same layers as the English one. `GET /api/nodes?language=` returns
merged manifests. The UI sends its language with every run.

Result sentences are re-rendered, not translated: the executor keeps each node's `template_values` (the
exact values the English sentence was filled with) and, for another language, renders the translated
template with them. The cache key is unchanged, so switching language never recomputes anything, and the
cached result itself stays English (localized copies are returned).

**Guarantees, tested** (`tests/unit/test_node_i18n.py`):

- every node has both translations, with only known ids, and every visible parameter label translated;
- each translated template uses exactly the same variables as the English one — a translation can neither
  drop nor invent a number (§2.3);
- every node with a template renders in each language from a real run (built-in templates plus
  `tests/unit/i18n_workflows.json`, readers included, files in a folder with spaces and Arabic and French
  characters), with no template syntax left and text that differs from English.

To make sentences translatable, impls pass values instead of English phrases: regression coefficients as
`{term, level, ref, b, p}`, the largest chi-square cell as `{row, col, obs, exp}`, factor groups and
correlations as lists, codes instead of names for methods and rotations. The English output of these nodes
was compared before and after and is identical, except the paired t-test's answer, which now says
"9.66 lower" instead of "-9.66 lower". Magnitude, direction and verdict words go through the `w` filter
(`reports/interpret.py`, `VOCABULARY`).

**Limits (stated in the docs).** Report titles, method names, table headers, check labels, warnings and
issue texts, chart titles and code comments stay English for now. Numbers keep the dot decimal (as in APA
and in the code export). In right-to-left text the UI keeps formulas such as `n = 300` or `p < .001`
left-to-right (`lib/bidi.ts`); Word and PDF reports render the engine's text as it is.
