# Write code in the code workspace (Preview)

The **Code** tab at the bottom of the window is a small RStudio-like workspace. It has a script editor,
a Python or R console, and panels for variables and plots. You can bring in the table of any node that
has run, and turn your script into a node of your own. An optional coding agent, **OpenCode**, can write
or change files for you, but only after you approve each change.

The workspace costs no memory until you use it. The Python console starts when you first press **Run**
and stops by itself after 10 idle minutes. R runs only while your code runs. The agent stops after
5 idle minutes. This keeps StatFlow usable on PCs with little RAM.

!!! note "Preview"
    The code workspace is new in 0.6.0-3. Your code runs with your own rights on your PC, like code in
    RStudio or a terminal. It is not a sandbox.

## Run code and see the result

1. Run your workflow once, so that its nodes have results.
2. Open the **Code** tab (bottom dock).
3. In **Load table as df**, pick a node. Its table appears in the console as `df`; for example,
   "df: 300 rows × 12 columns loaded".
4. Write code and press **Run** (or Ctrl+Enter).

Output appears under **Console**, errors in red with their line number, and new variables under
**Variables**. Plots made with matplotlib (Python) or base graphics (R) appear under **Plots**.

![Box plot made in the Python console](../assets/screenshots/workspace-plot.png)

![Console output and the variables panel](../assets/screenshots/workspace-console.png)

- **Python or R:** choose the language at the start of the toolbar. R uses your own R installation (it is
  never shipped with StatFlow). If R is not installed, the R option says so.
- **Files:** **Save** writes the script into the workspace folder. Files there, including files the agent
  writes, are listed in the file menu.
- **Restart** clears the variables. If code runs longer than 5 minutes, the console stops it and
  restarts, and the console says so.

## Save your script as a node

Press **Save as node** (Python). The node receives its input table as `df`. It passes on `result`, or
`df` if there is no `result`.

- **Parameters:** every top-level constant such as `minimum = 10` can become a node parameter. Tick it,
  and the node uses the value set in its inspector instead of the one in the code.
- **Random seed:** the node seeds `random` and NumPy before each run, so random results repeat.

![Saving a script as a node with one parameter](../assets/screenshots/workspace-save-node.png)

After **Save node**, press **Add to canvas**. The new node is connected to the selected node and appears
under *Custom* in the node list. Like every custom node, it runs in your workflows and its results are
cached.

## Let the coding agent help (optional)

The **Agent** panel uses [OpenCode](https://opencode.ai), a free open-source coding tool (MIT licence).
StatFlow does not include it, because it is about 130 MB. Install it yourself if you want it; StatFlow
finds it on your PATH, or set its path in the settings. StatFlow needs OpenCode **2.6 or a later 2.x
version**. With older versions StatFlow cannot enforce its approval rules, so it refuses them and asks you
to update (`opencode upgrade`).

StatFlow runs OpenCode with its own settings folder, so your own OpenCode setup is never read or changed.

1. Press **Start agent**. StatFlow lists the models OpenCode offers.
2. Choose a model. Each model is labelled with what happens to your data:
    - **on this PC**: a local model, for example through Ollama. Nothing leaves your computer.
    - **hosted, no retention**: a free hosted model whose official terms say it neither keeps nor trains
      on your requests. StatFlow shows the date it last checked those terms.
    - **hosted, check terms**: the provider may keep your requests or use them for training. These are
      hidden unless you tick **Show all models**.
3. The first time you choose a hosted model, StatFlow asks for your consent and says what will be sent.

![Consent before using a hosted model](../assets/screenshots/workspace-agent-consent.png)

4. Type a request, for example "Create outliers.py with a function that returns the values outside
   1.5 IQR", and press **Send**.

Every file change and every command waits for you. The card shows the file and its new content, or the
exact command. Choose **Allow once** or **Refuse**. There is no "always allow".

![The agent asks before writing a file](../assets/screenshots/workspace-agent-permission.png)

**Your data stays protected.** Unless your sharing level (Assistant tab) is **Full**, the agent cannot
read data files (CSV, Excel, SPSS, Stata, Parquet, SQLite) or the tables loaded into the console. It also
cannot change its own rules.

### Which model for a low-RAM PC?

Measured on an 8 GB laptop (December 2026):

| Setup | Memory | Result on a small coding task |
|---|---|---|
| OpenCode + free hosted model (DeepSeek V4.1 Flash Free) | 0.4–0.6 GB for OpenCode | correct code in about 5–12 s, approval asked before each write and command |
| OpenCode + local `qwen2.5:3b` (Ollama) | about 2 GB more for the model | wrong or no code, several minutes |

On PCs with little RAM, a hosted model is the setup that gives working help. Use a local model if
nothing may leave your computer and your PC has the memory for a larger one. See
[ADR 0029](../decisions/0029-code-workspace.md) for the full study.

## Troubleshooting

| Message | What to do |
|---|---|
| "That node has no result yet: run it first." | Run the workflow (▶), then load the table again. |
| "OpenCode is not installed" | Install OpenCode, then press **Check again**. Everything else in the tab works without it. |
| "OpenCode 1.x is too old for StatFlow" | Update OpenCode to 2.6 or a later 2.x version. |
| "The console was restarted: earlier variables are gone." | The console stopped after 10 idle minutes, after a 5-minute run, or after **Restart**. Load the table and run the code again. |
