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
  - {id: drop_missing, type: boolean, label: Ignore rows with missing values, default: false, level: expert}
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
and `column_kind`).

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

## Test it
Add a unit test in `tests/unit/` and, for any statistic, a reference case in `tests/reference/` with the
expected values and their source (R output, textbook page). Plugins outside the repository are loaded from
folders listed in the `STATFLOW_PLUGIN_PATH` environment variable and may use any licence
([plugin exception](https://github.com/azzazrachid/statflow-studio/blob/main/PLUGIN_EXCEPTION.md)).
