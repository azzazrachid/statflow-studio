# See the code behind a step

Every step on the canvas can show its code: the code StatFlow ran, the same analysis in Python and R, a
script that runs on its own, the packages it uses and a plain explanation.

**Open it:** double-click a node, or press **</>** at the bottom of the node. The code opens beside the
settings, so you can change a setting and watch the code change. Close it with **×**. (Double-clicking the
node's *name* still renames it.)

![The code inspector next to the settings of a t-test; the line reading the test version is highlighted](../assets/screenshots/code-inspector.png)

## The five views

| View | What it shows |
|---|---|
| **Executed code** | The file StatFlow runs for this step (`impl.py`), shown as it is, plus the StatFlow modules it calls (choose them in the file list). *Settings it is called with* lists the exact values passed to it. Because this is the file that runs, it cannot differ from what ran. |
| **Equivalent code** | The same analysis written in Python (SciPy, statsmodels, scikit-learn) or R. A badge says how closely it reproduces StatFlow's numbers (below). |
| **Standalone script** | A complete script for this step and the steps it needs: it reads the data file from the script's folder (put `students.csv` next to it), sets the random seed, and ends by printing the package versions (`sessionInfo()` in R). |
| **Dependencies** | The packages the step uses, with the versions installed in StatFlow, their licences and how to cite them. |
| **Explanation** | What the step does and every setting in effect, defaults marked. It is written from the node's description, without AI. |

**Copy** puts the code on the clipboard; **Download** saves it as a `.py` or `.R` file.

## Which lines does a setting control?

Point at a setting in the inspector, or move to it with the keyboard. The lines it controls light up in the
code: in the executed code, the lines that read it; in the equivalent and standalone code, the lines that
change when it changes. Change the setting and the code follows a moment later.

![Equivalent R code of the t-test; pointing at Confidence level highlights the t.test() line](../assets/screenshots/code-equivalent.png)

## How far can you trust the equivalent code?

Each language has a badge, and the levels are measured, not assumed:

- **Exact**: tested to give the same numbers as StatFlow (relative difference at most 1e-8).
- **Tolerance**: same method; the numbers agree within the stated relative difference (for example 1e-6
  for R's `glm()`, which stops at its own convergence tolerance).
- **Approximate**: the same analysis with a different algorithm or defaults; the badge's tooltip says
  what differs (for example R's automatic histogram bins).
- **Not verified yet**: no test compares this code with StatFlow's results yet.

A claim can depend on the settings. A histogram's R code is *exact* when you choose a number of bars or a
bar width, and *approximate* with an automatic rule. Logistic regression's R code is *tolerance 1e-6* in
Explain mode and *approximate* in Predict mode.

The claims are checked by StatFlow's parity tests: each one runs the generated Python and R code on sample
data and compares it with StatFlow's results. A node may claim *exact* or *tolerance* only for settings a
test runs. The latest measurements are on the [code parity page](../benchmarks/parity.md).

![Dependencies of the t-test: packages, versions, licences and citations](../assets/screenshots/code-dependencies.png)

## Edit as custom node (Expert)

Under **Expert**, **Edit as custom node** makes your own copy of the node in your StatFlow folder
(`toolboxes/custom/nodes/`) and points this step at it. The built-in node does not change, so other
workflows keep their results. You can then edit the copy's code under **Executed code** and press **Save
and run**. StatFlow checks that the code is valid Python with a `run()` function before saving. An edited
node's equivalent code is shown as *not verified*, and its results are recomputed after every edit.
