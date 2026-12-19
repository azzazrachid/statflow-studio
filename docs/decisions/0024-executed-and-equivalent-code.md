# 0024 — Executed code shown verbatim; equivalent code with a tested equivalence level

**Context.** Brief §6 requires that the code shown is the code executed, and that the second language is an
*equivalent* whose equivalence is proven by tests. Today `impl.py` runs and the inspector/export shows
`code_template`, which is not the same program.

**Decision.**
1. **Executed code** is the node's own Python: a pure function (in `impl.py`) whose source is displayed
   verbatim together with the bound parameter values. No separate template pretends to be what runs.
2. The **standalone script** (and the existing export) keeps the Python and R templates, but each node
   declares an **equivalence level** per secondary implementation: `exact` (1e-8), `tolerance` (declared,
   e.g. 1e-6), `approximate` (differences explained), `not_available`.
3. `tests/parity/` runs both implementations on reference data (R when installed; a CI job with R) and
   fails when a node claims more than it achieves. Charts are compared on their data (bin edges, counts).

**Consequences.** Nodes whose impl is not a clean function are refactored when they get their code view
(Stage 3). The existing R/Python script execution tests become the seed of the parity suite.
