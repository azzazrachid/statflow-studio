# 0011 — A small safe expression language for Filter and Compute

**Context.** Filter rows and Compute need formulas typed by non-programmers (`age >= 18 and track = 'Day'`,
`row_mean(q1, q2, q3)`), and project files are shared, so a formula must never run arbitrary code.

**Decision.** `core/statflow_core/data/expressions.py` parses formulas with Python's `ast` module and
evaluates a **whitelist** of node types over pandas Series — no `eval`, no attribute access, no
subscripts, no lambdas, no imports.

- Column names: bare identifiers or `` `back ticks` `` for names with spaces or non-ASCII letters.
- Friendly spellings, applied outside string literals only: a single `=` means equality, `<>` means `!=`,
  `AND`/`OR`/`NOT` in any case.
- A fixed function list (maths, summaries such as `mean`/`zscore`, row-wise `row_mean`…, logic
  `if_else`/`coalesce`/`is_missing`, text, dates) and constants `true`, `false`, `missing`, `pi`.
- Errors are `NodeError`s that name the unknown column or function and suggest the closest match.

**Consequences.** Formulas are portable (the code generators can translate the same tree to pandas and
R later) and safe to load from someone else's `.sflow`. Anything beyond the whitelist needs a new
function, added with tests.
