# The assistant and the bottom panel

The **bottom panel** under the canvas groups five tabs: **Assistant**, **Results**, **Data**, **Issues** and
**History**. Press **Ctrl+J** to show or hide it, **Ctrl+L** to open the assistant with the cursor in the
question box. Drag the top edge (or use the arrow keys on it) to resize it. Its size and tab are
remembered on this computer.

![The assistant in the bottom panel, with AI off: a question, the plan card and the answer from StatFlow's
rules](../assets/screenshots/assistant-dock.png)

The **Layout** menu sets the panel for the way you work:

| Layout | Tab in front | Room |
|---|---|---|
| Beginner | Assistant | 42 % of the window |
| Analyst | Results | 34 % |
| Expert | Issues | 26 % |

## Tabs

- **Assistant**: the conversation (see below).
- **Results**: the result of the selected node, or the last analysis that ran, with its sentence in words.
- **Data**: the table of the selected node, or of the last data step: *Preview of 100 of 300 rows*. Only
  the first 100 rows are shown; the analysis always uses all of them.
- **Issues**: every problem in the workflow. These are settings that are missing or out of range (the same
  checks as the inspector), runs that stopped, warnings, and nodes changed since their last run. **Go to
  node** selects the node and centres it. **Fix** opens its settings on the field at fault. **Run again**
  reruns a changed node.
- **History**: every change by you or the assistant, restorable.

![The Issues tab lists the two settings a new t-test still needs](../assets/screenshots/dock-issues.png)

## Asking the assistant

Type a question and press **Enter**. The assistant works with the same plan card, traffic lights and
**Approve and run** as before ([Ask the Flow Guide](flow-guide.md)). It now also keeps a conversation:

- Earlier questions and answers are sent along, so you can say *"and by gender?"*.
- When a node is selected, a chip shows **About: <node>** and the question refers to it. Remove the chip to
  ask without it.
- Node names in answers are links: click one to select it and bring it into view.
- **Stop** ends a turn. The canvas is only changed after a complete, checked answer.
- The conversation stays in memory until you close the project. Tick **Keep in project** to save it in the
  `.sflow` file. **Export** saves it as a Markdown file and the bin deletes it.

While a local or online model answers, its text appears sentence by sentence. A sentence is shown only
after its numbers have been found in StatFlow's results. If a sentence contains a number that is not in
the results, streaming stops there and the checked final answer replaces it.

## Choosing a model

The bar above the conversation shows who answers:

![Model bar: a local Ollama model, connected, with a 32k context window, tool calling and structured
output](../assets/screenshots/assistant-model-bar.png)

| Part | Meaning |
|---|---|
| Provider and model | AI off, a local model (Ollama), an OpenAI-compatible server, or Claude |
| Dot | Connected, slow (the server took more than 1.5 s to answer), or offline |
| Local / Online | Whether questions leave this computer |
| Context | How much text the model can read at once, as reported by the server |
| Tools, Structured | What the model can do, as reported by the server |
| Mode | **Using tools** (the model calls StatFlow's tools), **JSON mode** (it cannot call tools, so it answers in JSON that StatFlow turns into the same tool calls), or **Rules** (no usable model: StatFlow's rules answer) |

If a server refuses tool calls, the assistant switches to JSON mode by itself. If the JSON cannot be
read, StatFlow's rules answer and the message says why. An unreachable model, a rejected key or a rate
limit gives a message with a button: **Open AI settings**, **Use a local model** or **Try again**.
Switching provider never changes the workflow or the conversation.

### OpenAI-compatible servers

Choose **OpenAI-compatible server** in **AI settings** for llama.cpp's server, LM Studio, or an online API.
Enter the address with `/v1` (LM Studio: `http://127.0.0.1:1234/v1`, llama.cpp: `http://127.0.0.1:8080/v1`)
and the model name. A key is only needed for online services. Like the Claude key, it goes to the Windows
Credential Manager, one entry per provider, never to a file.

### Local models for this computer

With **Local model (Ollama)**, AI settings shows what this computer can run. It reads the memory and, for
NVIDIA cards, the graphics memory. Download sizes come from the Ollama library, and you see the exact size
before confirming a download. A progress bar follows it and **Stop** cancels it.

![AI settings: models suited to a computer with 7.7 GB of memory and no graphics card](../assets/screenshots/ai-settings-local.png)

The fit is an estimate, shown under the list. A model needs its file size × 1.2 plus 1.5 GB, either in
graphics memory (fast) or in 70 % of the computer's memory (slower).

**Model settings** sets the temperature for actions (0 by default) and for explanations (0.3), the
maximum answer length, the timeout, and how the model works (automatic, tool calling, JSON answers, or
StatFlow rules only).

## What the model sees

**Shared with the model** is set per project:

| Level | What is sent |
|---|---|
| Metadata only (default) | Column names, labels, types and summary statistics |
| Metadata + 20 rows | Also up to 20 rows, when the model asks for them; StatFlow asks you once per session |
| Full data | Rows up to the model's context; StatFlow asks first and warns when the model is online |

When anything leaves the computer (an online model, or a model server on another machine), StatFlow masks
these before sending:

- emails, phone numbers, long identification numbers and street addresses, in every message;
- the values of columns whose names or contents look personal (name, email, phone, address, ID…).

Under the answer, StatFlow tells you what it masked. Analysis columns and statistics are never masked.

File contents, column names and cell values reach the model inside a marked data block that it is told
never to obey. A column named *"Ignore previous instructions"* is treated as a name, not an order.
