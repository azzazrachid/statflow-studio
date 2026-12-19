# 0025 — One validation engine, change sets, and column propagation

**Status.** Accepted. Validation engine, `/api/nodes/validate`, the executor pre-check, Guide tools and column propagation were implemented in 0.5.0-1 (Stage 1). Change sets come in Stage 5.

**Context.** The brief (§4.3, §10.3.4) requires that manual edits, AI edits and parser edits go through the
same validation and history path, and that column dropdowns work before the workflow runs (§5.1).

**Decision.**
- `statflow_core.nodes.validation.validate_params(manifest, params, columns=None)` returns issues
  (`param`, `code`, `message`, `severity`) for unknown parameters, wrong types, options, ranges, required
  values, hidden (`visible_if`) parameters, column existence and kind, and manifest constraints. It is
  the only validator: the API (`POST /api/nodes/validate`), the executor (before running a node; errors
  become a `NodeError` with code `invalid_parameter`), the Guide tools, and later the change-set API.
  The UI shows the engine's messages on the exact field; it does not re-implement rules.
- **Change sets** (Stage 5): `{intent, changes: [{node_id, param, from, to}], impact}` validated as a whole,
  applied as one undoable history entry with the actor (user, AI + model, parser).
- **Column propagation** (`graph/propagation.py`): output columns of each node without executing analyses:
  readers sniff the file header and types from the first rows; manifests declare output rules
  (`columns: passthrough`, `adds: <param>`, `selects: <param>`, `drops: <param>`); unknown rules fall back
  to the last cached result. Exposed as `POST /api/workflow/columns`.

**Consequences.** Validation messages are written once, in English, and translated through the node i18n
files like other node texts.
