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

**Status (Stage 3, v0.5.0-3).** Implemented.
- `POST /api/nodes/code` (`codegen/inspect.py`) returns the node's `impl.py` and the `statflow_core` helper
  modules it imports, read from the files the engine imports (in the frozen build, sources are shipped as
  `core_src/` next to the bytecode built from them), with SHA-256 and the bound parameters; the equivalent
  snippets; a standalone script (`export(upto=, standalone=True)`: relative data path, seed, session info);
  dependencies (versions and licences from the installed distributions, citations); a deterministic
  explanation; and which lines each parameter controls (lines reading `params["x"]` in the executed code;
  lines that change when the parameter is perturbed in generated code).
- Manifests declare `equivalence: {python|r: claim | [claim…]}`, a claim being `{level, tolerance?, note?,
  when?}`; the first claim whose `when` matches the settings applies; undeclared → "not verified yet".
- `tests/parity/cases.yaml` (46 cases on the sample data) runs the generated scripts with Python and R and
  compares report values, or the whole output table, through CSV. A meta-test requires a case for every
  exact/tolerance claim under its `when`. CI job `parity` installs R with psych and tidyr. The suite found
  and fixed two template differences (pivot-longer row order; histogram templates now return the bins and,
  in R, use the same edges and left-closed intervals as NumPy). Report: `scripts/metrics/parity_report.py`
  → docs/benchmarks/parity.md.
- Not done: AI rephrasing of the explanation (the brief marks it optional); nodes without a parity case show
  "not verified yet".
