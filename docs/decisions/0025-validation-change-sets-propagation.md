# 0025 — One validation engine, change sets, and column propagation

**Status.** Accepted. Validation engine, `/api/nodes/validate`, the executor pre-check, Guide tools and column propagation were implemented in 0.5.0-1 (Stage 1); change sets in 0.5.0-5 (Stage 5, see below).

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

**Stage 5 (0.5.0-5).** `guide/changeset.py` validates a change set against the workflow as it is now:
unknown nodes and parameters, values (with colour names and option labels read as the parser reads them),
a `from` that no longer matches (*stale*), nodes the user did not refer to (*not_referenced*), problems the
change introduces (problems already there are not blamed on it), and structural operations. It adds the
mode switches a hidden setting needs (*implied*), computes the impact (the highest of the changes),
the downstream nodes and, for data-altering changes, rows and columns before and after. The parser
(`guide/commands.py`), the model (`propose_changes` tool) and diff-card edits (`POST /api/changes/validate`)
all go through it; the interface applies a valid set as one history step with its actor (`ai`, `parser`,
`user`). References are resolved by `guide/references.py`; `guide/interact.py` decides, before any model
call, whether to ask (ambiguous reference), run a slash command or answer with the parser.
