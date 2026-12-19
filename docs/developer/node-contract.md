# Writing a node

**What you will achieve:** add a new analysis step. **Time needed:** 15 minutes.

A node is a folder with two files:

```
toolboxes/<toolbox>/nodes/<node>/
├─ node.yaml   # manifest, validated by core/statflow_core/nodes/schema/node.schema.json
└─ impl.py     # def run(inputs, params, ctx) -> dict
```

## Manifest (essentials)
```yaml
id: explore.count_rows          # <toolbox>.<node>
name: Count rows
category: explore               # io | prep | explore | stats | survey | viz | bi | report
version: 1.0.0                  # bump when results can change: it enters the cache hash
engine: python
entrypoint: impl.py
inputs:  [{id: table, type: table, label: Data}]
outputs: [{id: n, type: scalar, label: Rows}]
parameters:
  - {id: drop_missing, type: boolean, label: Ignore rows with missing values, default: false, level: advanced}
help:
  summary: Count the rows of a table.
interpretation_template: "The table has {{ n }} rows."
code_template:
  python: "len({{ inp }})"
  r: "nrow({{ inp }})"
i18n: nodes.explore.count_rows
```
Port types: `table`, `model`, `chart`, `report_block`, `scalar`, `text`. Parameter types: `string`,
`integer`, `number`, `boolean`, `enum` (with `options`), `file`, `column` / `columns` (with `from_input`
and `column_kind`), `level` (with `levels_from`), `color` (`#rrggbb`).

### Parameter schema v2 (ADR 0023)
| Field | Meaning |
|---|---|
| `level` | `essential` (shown first) · `standard` (default) · `advanced` (closed group) · `expert` (closed group). `beginner` is read as `essential`. |
| `impact` | `cosmetic` · `analytical` · `data` · `structural`; defaults: `data` for io/prep, `cosmetic` for viz look options, else `analytical` |
| `aliases` | other words for the setting (command parser, Flow Guide) |
| `unit`, `step` | `fraction` accepts `25%` → 0.25; `percent` accepts `25%` → 25; `step` for number inputs |
| `affects_cache` | `false` for options that only change the look; with a `render` function (below) they stay out of the cache key |
| `visible_if` | show (and validate) only when other settings have these values |

Manifest-level rules:

```yaml
constraints:            # checked by the validation engine, message shown on the field in `require`
  - {when: {penalty: [l1]}, require: {solver: [liblinear, saga]}, message: "L1 needs liblinear or saga."}
columns: {rule: passthrough}        # filter/sort: output columns = input columns
# or {selects: keep, drops: drop}   # select columns: kept/dropped columns named by parameters
cost: heavy             # optional: under the manual run policy this node waits for ▶ (also any input > 100,000 rows)
equivalence:            # how closely code_template reproduces impl.py, per language (ADR 0024)
  python: {level: exact}                       # exact = relative difference ≤ 1e-8
  r:
    - {when: {bins_rule: [count, width]}, level: exact}
    - {level: approximate, note: "R's automatic bins differ from NumPy's."}
```

**Equivalence claims.** Levels: `exact`, `tolerance` (give `tolerance`, a relative difference), `approximate`
(give a `note` saying what differs). The first claim whose `when` matches the settings applies; a language
without a claim is shown as *not verified yet*. Claim `exact` or `tolerance` only together with a case in
`tests/parity/cases.yaml` whose settings match the claim's `when`; `test_parity.py` fails otherwise, and
fails when a script does not reproduce the engine's numbers at the claimed level. `uv run python
scripts/metrics/parity_report.py` writes the measured differences to docs/benchmarks/parity.md.

Translations can override constraint messages with a `constraints:` list (same order as the manifest).

**Changing parameters of an existing node.** Bump `version` and register an idempotent migration in
`core/statflow_core/project/node_migrations.py` (`@migration("viz.histogram", "2.0.0")`). Old workflows are
migrated before hashing, running and code export. `tests/regression` must stay green: existing workflows
give identical results.

## Translations (optional)

Add `i18n/fr.yaml` and `i18n/ar.yaml` next to `node.yaml` to show the node in French and Arabic:

```yaml
name: Compter les lignes
inputs: {table: Données}
outputs: {count: Nombre}
parameters:
  column: {label: Variable, description: Laissez vide pour toutes., option_labels: {all: Toutes}}
help:
  summary: Compter les lignes d'une table.
interpretation_template: "La table a {{ n }} lignes."
```

Every key is optional; anything missing falls back to English. The translated template must use exactly
the variables of the English one (no number may be dropped or added), and it is rendered with the same
values, so pass values to `ctx.interpret(...)` / `template_values`, not English phrases. Words such as
`small`, `large`, `positive` can go through the `w` filter (`{{ magnitude | w }}`). See
[ADR 0021](../decisions/0021-node-translations.md).

## Implementation
```python
from statflow_core.nodes.types import NodeContext, NodeError


def run(inputs, params, ctx: NodeContext):
    df = inputs["table"]
    if params["drop_missing"]:
        df = df.dropna()
    if df.empty:
        raise NodeError("The table is empty.", why="No rows are left.", fix="Check the filters upstream.")
    n = int(len(df))
    ctx.extra["interpretation"] = ctx.interpret(n=n)  # only computed values
    return {"n": n}
```

### Look-only re-render (optional)

A node whose look options are marked `affects_cache: false` can add a `render` function. Those options are
then left out of the cache key; on a cache hit the executor calls `render` with the cached outputs instead of
recomputing (the result stays `cached`, with `info["rendered_ms"]`):

```python
def run(inputs, params, ctx):
    table = compute(inputs, params)  # everything that depends on analytical settings
    ctx.extra["interpretation"] = ctx.interpret(...)
    return render(inputs, params, ctx, {"bins": table})


def render(inputs, params, ctx, computed):  # only look options may change what it draws
    return {"bins": computed["bins"], "chart": spec_from(computed["bins"], params)}
```

`render` must not change numbers or sentences: warnings and the interpretation come from the cached run.

## Test it
Add a unit test in `tests/unit/` and, for any statistic, a reference case in `tests/reference/` with the
expected values and their source (R output, textbook page). To claim an equivalence level, add a parity
case: the node, its settings, and per language an expression for each compared value (`{out}` is the node's
variable in the generated script), or `table: true` to compare the output table.

The code inspector shows `impl.py` verbatim and the `statflow_core` modules it imports; it marks the lines
that read `params["x"]` or `params.get("x")` as controlled by parameter `x`, so read parameters that way. Plugins outside the repository are loaded from
folders listed in the `STATFLOW_PLUGIN_PATH` environment variable and may use any licence
([plugin exception](https://github.com/azzazrachid/statflow-studio/blob/main/PLUGIN_EXCEPTION.md)).
