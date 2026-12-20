# Change nodes by typing

You can change any node from the assistant box: mention it, say what you want, and check the change
before it is applied. This works with AI off: simple commands are understood by StatFlow itself,
instantly, without a model. A model (local or online) handles the requests StatFlow does not understand
on its own.

![A typed command on a histogram: the diff card shows each setting before and after, with Apply, Edit and
Reject](../assets/screenshots/change-card.png)

## Mention a node with @

![Typing @hist lists the matching nodes](../assets/screenshots/mention-list.png)

Type **@** in the assistant box (Ctrl+L). A list of the nodes appears; type a few letters to narrow it,
use the arrow keys, and press **Enter** or **Tab**. Hovering an entry outlines the node on the canvas.

- When two nodes have the same name, the list adds the variable: *Histogram (final_grade)* and
  *Histogram (age)*.
- The mention is stored as the node's id (for example `@histogram_2`), so it still works after you rename
  the node. In the conversation it shows the node's name; click it to go to the node.
- **@node.column** refers to a variable, for example `@read_1.final_grade`.
- **#node** refers to a result: `#t_test_1` on its own explains that result.
- **/** at the start lists the commands below.

You can also write naturally: *the histogram*, *the histogram of age*, *all charts*, *all histograms*,
*the node after cleaning*, *everything upstream of the regression*. If a phrase fits more than one node,
the assistant asks which one, with a button for each. It never guesses.

## Typed commands

A command is a list of settings and values, separated by commas or *and*:

| Command | What changes |
|---|---|
| `@histogram_1 bins 30, colour dark blue, no grid` | Binning rule → Fixed number of bars (needed for the bars), Number of bars 30, Bar colour dark blue, Grid lines off |
| `@logistic_1 test size 25%, seed 123, balanced classes` | Goal → Predict (needed for a test set), Test share 0.25, Random seed 123, Class weight Balanced |
| `@t_test_1 confidence level 99%` | Confidence level 0.99 |
| `@outliers_1 use z-scores with a threshold of 3` | How to find outliers → more than k standard deviations, k 3 |
| `@histogram_1 30 intervalles, couleur bleu foncé, sans grille` | the same in French |
| `remove @bar_chart_1` | removes the node (asks for confirmation) |

- Settings are recognised by their name, their label or their other names (aliases), in English, French
  and Arabic. Values can be numbers, percentages ("25%", "a quarter"), on/off words ("no grid", "show the
  normal curve"), option names ("Spearman", "winsorize") or colour names.
- Colour names map to a colour-blind-safe palette (the Okabe–Ito colours and darker or lighter variants).
  You can also type a code such as `#AA3377`.
- When a setting only applies in another mode, the mode is switched too and the card marks it *needed for
  this change*. This also applies to changes a model proposes.
- If part of a command is not understood, nothing is changed. The assistant says which part it did not
  understand and lists the node's settings. With a model selected, the model gets the request.

With a node selected, you can leave out the mention: *bins 12* changes the selected node.

## The diff card

Every change, typed or proposed by a model, appears as a card. It shows each setting, **before → after**,
with a tick when the new value is valid, and an **impact** label:

| Impact | Examples | What happens |
|---|---|---|
| **Cosmetic** | colours, titles, bins of a chart | Apply; statistics are not recomputed |
| **Analytical** | test variant, confidence level, solver | Apply; results are marked as changed |
| **Changes the data** | missing values, outliers, filters | The card shows rows before and after and the steps that will run again; **Apply** asks for a confirmation |
| **Changes the workflow** | removing or reconnecting nodes | The card lists what is removed; **Apply** asks for a confirmation |

- **Apply** makes the change as one step of the history: **Undo** on the card, Ctrl+Z or the History tab
  takes it back. The inspector marks settings set by a command (*cmd*) or by the assistant (*AI*).
- **Edit** lets you change the values on the card. StatFlow checks them again before you apply them.
- **Reject** leaves the workflow as it is.
- After a cosmetic change, the card can offer **Apply the same to the other …** for nodes of the same
  kind. That is a new card; nothing is extended without you.
- The assistant only changes the nodes you referred to. A proposal that touches another node is refused
  before you see it.
- In **AI settings** you can choose to apply cosmetic changes without the extra click. They still appear
  in the conversation and can still be undone. This is off by default.

## Commands

| Command | What it does |
|---|---|
| `/explain #node` | Explains a result: the node's own sentences with AI off, or a checked explanation with a model |
| `/check-assumptions #node` | Lists the assumption checks of a result with their traffic lights |
| `/suggest-next` | Suggests next steps from the workflow: nodes to run, pitfalls, results to explain |
| `/fix-issues` | Proposes resetting invalid settings to their defaults, and lists problems that need you |
| `/describe-data` | Rows, columns and the measurement level of each column |
| `/report` | Opens the report |
| `/undo` | Undoes the last change |

## How well it works

The instructions of the evaluation set and the results of each run are in
[AI action evaluation](../benchmarks/ai_actions.md). With AI off, everything StatFlow answers is correct.
Requests it does not understand are left for a model or for you. No run has changed a node that was not
referred to.
