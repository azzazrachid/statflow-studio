# 0014 — Knowledge base and rules engine have the final word

**Context.** §7 asks for a Method Advisor with traffic lights, a Pitfall guardian and a Flow Guide that
may use an AI model. A model can propose a wrong test; non-experts cannot tell.

**Decision.** Statistical knowledge lives in versioned YAML under `knowledge/`: `methods.yaml` (goals,
methods, required measurement levels, assumption checks, alternatives if a check fails), `assumptions.yaml`,
`pitfalls.yaml` (causal wording, multiple testing, collinearity, small groups …) and `glossary.<lang>.yaml`.
`statflow_core.advisor` is deterministic:

- `plan_from_question` turns a question and the data profile into a `Plan` (goal, outcome, group, items,
  scales …) with multilingual patterns (English, French, Arabic; accents and Arabic diacritics folded).
- `recommend(plan, df)` returns options with green/amber/red checks computed on the data; a red check
  switches to the method's `alternative_if_violated`.
- `verify(node, params, plan, df)` marks any analysis node not produced by the rules as **unverified**,
  whoever added it (user or AI). Data steps without a `report_block` output are not verified.
- The *questionnaire* goal expands into several analyses: reverse-worded items (negative corrected
  item–total correlation), reliability per scale (scales grouped from numbered item names), factor
  analysis when there are ≥ 2 scales and ≥ 6 items, scale scores.

**Consequences.** Adding a method means a YAML entry plus a node, not code in the Guide. The planner is
measured by `tests/guide_eval/` (50 scenarios); with AI off it is the baseline every model is compared to.
