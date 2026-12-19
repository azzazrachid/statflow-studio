# 0023 — Parameter schema v2 and node migrations

**Status.** Accepted. Implemented in 0.5.0-1 (Stage 1): schema fields, four levels, units, constraints, column rules, node `version` and idempotent migrations (first: Histogram 2.0.0).

**Context.** The next phase (brief §5.1, §10.3) wants each parameter defined once — type, range, default,
conditions, aliases, impact — driving the UI, validation, the AI, the parser, the cache and the docs, and
old projects migrated automatically. Manifests already declare most of this (ADR 0002).

**Decision.** Extend `node.schema.json`, do not replace it:

- `level`: `essential` (shown on the node), `standard` (inspector), `advanced` (collapsed), `expert`
  (Expert mode). The old values stay valid: `beginner` means `essential`; no level means `standard`.
- New parameter fields: `impact` (`cosmetic` · `analytical` · `data` · `structural`; default by category:
  charts cosmetic, prep data-altering, others analytical), `aliases` (words the command parser and the AI
  accept), `unit`, `step`, `affects_cache` (default `true`), and a `color` type.
- Manifest-level `constraints`: declarative cross-field rules `{when: {param: values}, require: {param:
  values}, message}` with a plain-language message; no code in manifests.
- Workflow nodes may carry `version` (the node version their parameters were written for). Missing means a
  project saved before this change. `project/migrations.py` holds per node-type migration functions
  applied in version order; each is idempotent, so applying them to an already migrated node is harmless.
  Migrations run when a workflow is run and when a project is opened, before hashing.

**Consequences.** Plugins keep working unchanged. A node whose parameters change shape bumps its major
version and ships a migration plus a regression test that old workflows give identical results.
